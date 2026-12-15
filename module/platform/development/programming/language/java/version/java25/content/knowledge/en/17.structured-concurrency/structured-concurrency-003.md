# Choosing Result Aggregation Policies and Handling Success or Failure

> **Chapter:** Structured Concurrency  
> **Module Scope:** `JAVA_VERSION_JAVA25` — organizing concurrent tasks into a single unit of work with a clear lifecycle, outcome, and cancellation rules; combining virtual threads, error handling, and observability.  
> **Goal:** Choose the right `Joiner` for the business requirement: needing all results, needing only one successful result, wanting to collect both successes and failures, or wanting to cancel when a condition is met; know how to read `Subtask` states, handle exceptions, timeouts, and cancellation without leaking tasks.  
> **Version Milestone:** Java 25 puts `StructuredTaskScope` and `Joiner` into **fifth preview** via JEP 505. Examples labeled **JDK 25** use the exact preview API of this release and require `--enable-preview`. As of **27/11/2026**, JDK 27 remains in seventh preview; JEP 543 has been integrated into the JDK 28 branch to become a final API, but JDK 28 has not yet shipped GA. This article clearly distinguishes versions so old API names are not used as guidance for newer runtimes.

A request often needs to call multiple independent services: fetching a customer profile, retrieving orders, checking inventory, or querying multiple data sources. We can run these tasks concurrently, but the **result aggregation policy** must come from business requirements:

- A dashboard needs both profile and orders: missing one part leaves the request incomplete.
- Finding a price from multiple providers: only the first valid result is needed, and the remaining requests can be cancelled.
- Aggregated report from multiple optional sources: need to collect successful parts and record failed sources.
- Checking a group of nodes: once enough healthy nodes or approval votes are reached, remaining tasks can be stopped.

`StructuredTaskScope` groups subtasks into a scope. `Joiner` decides what the scope waits for, when to cancel remaining work, and what shape the result of `join()` takes. Choosing a Joiner means choosing the **completion rule of a unit of work**, not just how to call an API.

## 1. Model: fork, join, aggregate, and close

In Java 25, `StructuredTaskScope` is a preview API in `java.util.concurrent`. A scope is typically opened with `try-with-resources`:

```java
try (var scope = StructuredTaskScope.open()) {
    Subtask<User> user = scope.fork(() -> userService.load(userId));
    Subtask<List<Order>> orders =
            scope.fork(() -> orderService.load(userId));

    scope.join();

    return new Dashboard(user.get(), orders.get());
}
```

Sequence:

1. **Open:** the current thread opens the scope and becomes the owner.
2. **Fork:** each `fork` creates a subtask running concurrently on a separate thread; a virtual thread by default.
3. **Join:** the owner waits for subtasks to complete or for a Joiner condition to occur.
4. **Aggregate:** the owner reads results/exceptions according to the chosen policy.
5. **Close:** try-with-resources closes the scope; incomplete subtasks are interrupted and the scope waits for them to finish.

```mermaid
flowchart TD
    A[Owner opens StructuredTaskScope] --> B[Fork subtask A]
    A --> C[Fork subtask B]
    A --> D[Fork subtask C]
    B --> E{Subtask completed?}
    C --> E
    D --> E
    E --> F[Joiner applies policy]
    F --> G{Outcome reached?}
    G -- Not yet --> E
    G -- Yes --> H[Join returns result or exception]
    H --> I[Owner aggregates results]
    I --> J[Close scope and wait for child threads to finish]
```

### Structural Rules to Remember

- Only the **owner thread** that opened the scope may call `fork`, `join`, and `close`.
- `join` must be called after forking subtasks; do not fork more after joining.
- `join` may only be called once on a scope.
- `Subtask.get()` may only be read after joining and when the subtask is in the `SUCCESS` state.
- `Subtask.exception()` may only be read after joining and when the subtask is in the `FAILED` state.
- `close()` waits for child threads to finish. Sending an interrupt does not mean the JVM forcibly stops an uncooperative thread.

If a subtask is cancelled before completing, its result may be in the `UNAVAILABLE` state; neither `get()` nor `exception()` may be called for this state.

## 2. What Does Joiner Decide?

`Joiner<T,R>` in the Java 25 API is the subtask completion coordination policy:

- `T`: the result type of a subtask.
- `R`: the result type returned by `scope.join()`.
- `onFork`: called when a subtask is forked.
- `onComplete`: called when a subtask completes successfully or fails.
- `result()`: produces the final result for the owner after the joiner finishes.

A Joiner can request the scope to **short-circuit (cancel early)** once enough information is available. Upon cancellation, the scope stops accepting new work and interrupts incomplete subtasks. Subtasks must react to interrupts so the scope closes quickly.

### Built-in Joiners in JDK 25

| Joiner | Result of `join()` | When a Subtask Fails | When Appropriate |
|---|---|---|---|
| `awaitAllSuccessfulOrThrow()` | `null` | Cancels scope and throws `FailedException` | All must succeed; subtasks may return different types |
| `allSuccessfulOrThrow()` | `Stream<Subtask<T>>` in fork order | Cancels scope and throws `FailedException` | All must succeed; all subtasks share the same type |
| `anySuccessfulResultOrThrow()` | Result of the first successful subtask | Throws only when all fail | Only one valid response source is needed |
| `awaitAll()` | `null` | Does not cancel scope and does not throw on subtask failure | Need to wait for all and then manually classify successes/failures |
| `allUntil(predicate)` | `Stream<Subtask<T>>` | According to application-defined predicate | Cancellation policy based on threshold, quorum, or custom condition |

`StructuredTaskScope.open()` without passing a Joiner is equivalent to opening a scope with `awaitAllSuccessfulOrThrow()`. Therefore, the default is **fail-fast when any subtask fails**.

Do not choose a Joiner solely because its name sounds right. Answer three questions first:

1. Does the business logic require all results or only one result?
2. If one subtask fails, are the remaining subtasks still valuable?
3. Does the owner need an aggregated result or does it need to inspect each subtask's state individually?

## 3. Policy 1 — All Subtasks Must Succeed

Use `awaitAllSuccessfulOrThrow()` when a request is only valid if **every required source** returns a result. For example, building a customer detail page requires a profile and order history; if one part is missing, a complete response cannot be returned.

### JDK 25 Example: Different Result Types

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;
import java.util.concurrent.StructuredTaskScope.Joiner;

record Dashboard(User user, List<Order> orders) {}

static Dashboard loadDashboard(String userId)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            Joiner.awaitAllSuccessfulOrThrow())) {

        Subtask<User> user =
                scope.fork(() -> userService.load(userId));

        Subtask<List<Order>> orders =
                scope.fork(() -> orderService.load(userId));

        // Returns normally only if both subtasks succeed.
        scope.join();

        return new Dashboard(user.get(), orders.get());
    }
}
```

`join()` returns `null` because the Joiner only waits for all to succeed; the owner reads each result via the `Subtask` handles. This is the right choice when each subtask returns a different type.

### If a Subtask Fails

Suppose `orderService.load` throws `IOException`:

- Joiner detects the failed subtask.
- The scope is cancelled.
- The thread executing the remaining subtask receives an interrupt.
- `join()` throws `StructuredTaskScope.FailedException`; the original exception is in `getCause()`.
- `close()` still waits for child threads to actually finish before exiting try-with-resources.

No half-complete Dashboard result is returned under this policy.

### Handling Exceptions from join

```java
static Dashboard loadDashboard(String userId)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open()) {
        var user = scope.fork(() -> userService.load(userId));
        var orders = scope.fork(() -> orderService.load(userId));

        scope.join();
        return new Dashboard(user.get(), orders.get());

    } catch (StructuredTaskScope.FailedException e) {
        Throwable cause = e.getCause();

        if (cause instanceof java.io.IOException ioe) {
            throw new DashboardUnavailableException(
                    "Cannot load required dashboard data", ioe);
        }

        throw new DashboardUnavailableException(
                "Dashboard subtask failed", cause);
    }
}
```

This example uses the default Joiner, equivalent to `awaitAllSuccessfulOrThrow()`. In the Java 25 API, `FailedException` is a preview API exception; it wraps the failure from the subtask in `cause`. If multiple subtasks fail close together, do not assume all errors can be collected via `FailedException`; this policy stops at the first failure processed by the Joiner.

**When to use:** results must be complete, partial data is insufficient to fulfill the business operation, and remaining work does not need to continue after the first failure.

## 4. Policy 2 — All Succeed and Share the Same Result Type

If all subtasks return the same type, `allSuccessfulOrThrow()` lets `join()` return a stream of subtask handles in fork order. Results are then retrieved using `Subtask.get()`.

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

static List<String> loadReplicas(String key)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allSuccessfulOrThrow())) {

        scope.fork(() -> replicaA.read(key));
        scope.fork(() -> replicaB.read(key));
        scope.fork(() -> replicaC.read(key));

        return scope.join()
                .map(Subtask::get)
                .toList();
    }
}
```

Differences from `awaitAllSuccessfulOrThrow()`:

- `allSuccessfulOrThrow()` is suitable when all subtasks have the same result type and the owner wants the full list.
- `awaitAllSuccessfulOrThrow()` is suitable when subtasks have different types and the owner holds individual handles.
- Both cancel the scope and throw `FailedException` if a subtask fails.

The element order in the stream is **fork order**, not subtask completion order. If replica B responds before A, the results are still ordered A, B, C.

Do not call `Subtask.get()` before `join()`. There is no need to manually wait on each handle with `get()`; Joiner handles waiting as a single unit.

## 5. Policy 3 — Only the First Successful Result Needed

Use `anySuccessfulResultOrThrow()` when there are multiple alternative sources and only **one successful source** is needed. Examples:

- Reading cache from two replicas.
- Calling multiple price quote providers.
- Querying fallback endpoints.
- Finding a healthy node in a group of equivalent nodes.

```java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

static Quote findFirstAvailableQuote(String productId)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<Quote>anySuccessfulResultOrThrow())) {

        scope.fork(() -> supplierA.quote(productId));
        scope.fork(() -> supplierB.quote(productId));
        scope.fork(() -> supplierC.quote(productId));

        // The first successful result will be returned.
        return scope.join();
    }
}
```

When a subtask succeeds:

1. Joiner receives the successful result.
2. The scope cancels the remaining subtasks.
3. Remaining threads receive an interrupt.
4. `join()` returns the result of the successful subtask.

If all subtasks fail, `join()` throws `FailedException` with the exception of one failed subtask as the cause. If no subtasks were forked, the Joiner's `result()` throws `NoSuchElementException` and `join()` wraps that error in `FailedException`.

**"First" means the first to complete successfully**, not the subtask forked first. There is no guarantee that supplier A is preferred just because it was forked before B. If business logic requires prioritizing suppliers in order, build a custom policy instead of relying on a race between results.

### Do Not Use This Policy for Tasks with Non-Cancellable Side Effects

For example, do not send three real payment commands and pick the first successful result. Once one command succeeds, the other two receive an interrupt, yet they may have already sent transactions to the external system. Cancellation does not undo side effects.

Use this policy for read operations or safely cancellable tasks; for write commands, idempotency keys, confirmation protocols, and separate compensation mechanisms are required.

## 6. Policy 4 — Wait for All, Manually Handle Each Success and Failure

Some business requirements accept partial results: generating aggregated reports, reading data from multiple optional sources, or collecting statuses from a group of nodes. In such cases, you do not want one minor failure to cancel the remaining work.

In JDK 25, use `awaitAll()`:

```java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

record SourceResult(String source, String value, Throwable failure) {}

static List<SourceResult> collectSources()
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<Object>awaitAll())) {

        Subtask<String> primary =
                scope.fork(() -> sourceA.fetch());

        Subtask<Integer> secondary =
                scope.fork(() -> sourceB.count());

        Subtask<String> archive =
                scope.fork(() -> sourceC.fetch());

        // Wait for all subtasks; a failure in one does not cancel the others.
        scope.join();

        var results = new java.util.ArrayList<SourceResult>();

        collectString("primary", primary, results);

        if (secondary.state() == Subtask.State.SUCCESS) {
            results.add(new SourceResult(
                    "secondary",
                    Integer.toString(secondary.get()),
                    null));
        } else if (secondary.state() == Subtask.State.FAILED) {
            results.add(new SourceResult(
                    "secondary", null, secondary.exception()));
        }

        collectString("archive", archive, results);
        return List.copyOf(results);
    }
}

static void collectString(
        String source,
        Subtask<String> task,
        List<SourceResult> results) {

    switch (task.state()) {
        case SUCCESS ->
                results.add(new SourceResult(source, task.get(), null));
        case FAILED ->
                results.add(new SourceResult(source, null, task.exception()));
        case UNAVAILABLE -> {
            // Can only happen if the scope was cancelled before the task completed.
        }
    }
}
```

With `awaitAll()`:

- `join()` waits for all subtasks to complete.
- A failing subtask does not automatically cancel other subtasks.
- `join()` does not throw an exception solely because a subtask failed.
- The owner must check `Subtask.state()` to know the outcome.
- `get()` is only valid for `SUCCESS`; `exception()` is only valid for `FAILED`.

### Three States of Subtask

| State | Meaning | Allowed Call |
|---|---|---|
| `SUCCESS` | Subtask completed and has a result | `get()` |
| `FAILED` | Subtask terminated with an exception/error | `exception()` |
| `UNAVAILABLE` | Result not available, task did not complete or completed after scope was cancelled | Do not call `get()`/`exception()` |

Never call `get()` unconditionally after `awaitAll()`. This Joiner does not turn errors into default values; it simply waits for everything and leaves the owner to decide how to aggregate.

**When to use:** data sources are independent, reports can display partial results, or business logic needs to log every failure rather than stopping at the first failure.

## 7. Policy 5 — Cancel When a Condition Is Met with allUntil

`allUntil(predicate)` creates a custom policy based on the state of each completed subtask. The predicate is invoked when a subtask succeeds or fails; if it returns `true`, the scope is cancelled.

Example: calling five redundant services, continuing until **two failures** occur; once the second failure appears, cancel the remaining work to avoid wasting further resources.

```java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;
import java.util.concurrent.atomic.AtomicInteger;

static List<Subtask<String>> queryUntilTwoFailures()
        throws InterruptedException {

    var failedCount = new AtomicInteger();

    var joiner = Joiner.<String>allUntil(subtask ->
            subtask.state() == Subtask.State.FAILED
                    && failedCount.incrementAndGet() >= 2);

    try (var scope = StructuredTaskScope.open(joiner)) {
        scope.fork(() -> serviceA.query());
        scope.fork(() -> serviceB.query());
        scope.fork(() -> serviceC.query());
        scope.fork(() -> serviceD.query());
        scope.fork(() -> serviceE.query());

        return scope.join().toList();
    }
}
```

The returned result is a list of subtask handles in fork order. The list may contain:

- `SUCCESS`: has a result.
- `FAILED`: finished with an error.
- `UNAVAILABLE`: had not finished when the scope was cancelled, or was not started because the scope was already cancelled.

### Why Use AtomicInteger?

Joiner's `onComplete` is called from threads executing subtasks; multiple subtasks may complete simultaneously. The predicate must therefore be **thread-safe**. `AtomicInteger` ensures the failure count does not lose updates when multiple threads increment the counter concurrently.

Do not use an ordinary `int failedCount` variable updated by multiple threads without synchronization. If the predicate needs richer state, use appropriate synchronization structures or implement a thread-safe custom Joiner.

### Reading Results After Reaching the Condition

```java
List<Subtask<String>> completedOrUnavailable = queryUntilTwoFailures();

for (Subtask<String> task : completedOrUnavailable) {
    switch (task.state()) {
        case SUCCESS -> consume(task.get());
        case FAILED -> recordFailure(task.exception());
        case UNAVAILABLE -> recordCancelledOrUnfinished();
    }
}
```

In this example, the `queryUntilTwoFailures()` helper already called `join()` exactly once and returned the list for the owner to iterate over. Do not call `join()` a second time on the same scope.

`allUntil` can also implement a quorum or success threshold. For instance, the predicate can cancel once three approval votes are gathered; after joining, the owner reads the collected statuses and results. However, if only the first successful result is needed, `anySuccessfulResultOrThrow()` is simpler and clearer.

## 8. Business Error Handling: Which Errors Should Fail the Scope?

Not every "no data" case is a failure that should cancel the scope. Distinguish carefully:

| Situation | Appropriate Representation | Reason |
|---|---|---|
| Required service is unreachable | Subtask throws exception | Overall result is invalid |
| An optional source has no data | `Optional.empty()` or business result type | Valid outcome, not necessarily an execution failure |
| Secondary source fails, report still usable | Collect `FAILED` state and aggregate the rest | Partial results accepted |
| One successful source response suffices | `anySuccessfulResultOrThrow()` | No need to wait for remaining sources |
| Transient error has a valid fallback | Handle fallback inside subtask | Do not trigger fail-fast for a business-handled error |
| Programming bug or invariant violation | Let exception propagate | Do not mask serious errors with fake results |

### Putting Fallback Inside the Subtask When It Is a Business Outcome

Java 25 Javadoc recommends that if a specific exception leads to a default value, it can be handled right inside the subtask rather than letting the subtask fail for the owner to handle afterward.

```java
Subtask<Profile> profile = scope.fork(() -> {
    try {
        return profileService.load(userId);
    } catch (ProfileNotFoundException e) {
        return Profile.empty(userId);
    }
});
```

If `ProfileNotFoundException` is a normal condition per the business contract, returning `Profile.empty` lets the subtask finish successfully. Conversely, `DatabaseUnavailableException` may still need to be thrown to trigger fail-fast.

Do not catch every `Exception` and return an empty object. That turns system errors, timeouts, and programming bugs into seemingly valid data, making incidents hard to detect.

### Classifying Exceptions at the Owner

With JDK 25's fail-fast Joiner, the owner can catch `StructuredTaskScope.FailedException` and inspect `getCause()`:

```java
try (var scope = StructuredTaskScope.open()) {
    var account = scope.fork(() -> accountService.load(id));
    var balance = scope.fork(() -> balanceService.load(id));

    scope.join();
    return new AccountView(account.get(), balance.get());

} catch (StructuredTaskScope.FailedException e) {
    Throwable cause = e.getCause();

    if (cause instanceof java.io.IOException ioe) {
        throw new AccountReadException("Remote service unavailable", ioe);
    }

    if (cause instanceof IllegalArgumentException invalid) {
        throw invalid;
    }

    throw new AccountReadException("Unexpected concurrent failure", cause);
}
```

`FailedException` is the outer wrapper created by the Joiner policy; the cause is the error from the subtask. If no error translation is needed, the exception can propagate up to a higher-level handler for logging and error response creation.

## 9. Timeout Is a Separate Completion Condition

A scope can be opened with a timeout. In JDK 25, timeout configuration is passed via a `Configuration` transformation function:

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

static List<String> loadAllWithTimeout()
        throws InterruptedException {

    Duration timeout = Duration.ofSeconds(2);

    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allSuccessfulOrThrow(),
            config -> config.withTimeout(timeout))) {

        scope.fork(() -> serviceA.load());
        scope.fork(() -> serviceB.load());

        return scope.join()
                .map(Subtask::get)
                .toList();
    }
}
```

In JDK 25:

- The timeout starts **when the scope is opened**, not when `join()` is called.
- If time runs out before or while `join()` is waiting, the scope is cancelled.
- `join()` throws `StructuredTaskScope.TimeoutException`.
- Incomplete subtasks receive an interrupt; `close()` still waits for them to finish.

Timeout is a different outcome from an exception caused by a failed subtask. Handle it separately to distinguish "a data source reported an error" from "the overall work exceeded the allotted time."

### Choosing Timeout According to Request Budget

If an HTTP request has a 3-second deadline, do not grant 3 seconds independently to each subtask. Total wait time must fit within the request budget, including opening the scope, sending requests, aggregating results, and building the response.

Configure timeouts on the HTTP/database clients so I/O calls actually stop or finish when cancelled. StructuredTaskScope sends an interrupt, but cannot force an I/O library that does not support cancellation to stop instantaneously.

## 10. Cancellation and Proper Interrupt Handling

When Joiner cancels the scope, running subtasks are interrupted. Java does not forcibly terminate threads. Every subtask must respect interruption and release resources.

Example:

```java
static Result fetchRemote() throws IOException, InterruptedException {
    try {
        return httpClient.fetch();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw e;
    }
}
```

If the called API throws `InterruptedException`, let the exception propagate if the signature permits. If caught to convert into another exception, restore the interrupt status before rethrowing.

Mistakes to avoid:

- Swallowing `InterruptedException` and continuing execution.
- Waiting on I/O with no timeout or cancellation mechanism.
- Running a long loop without checking for interruption.
- Holding locks or resources long after being cancelled.
- Assuming `close()` will immediately stop threads.

If a subtask ignores interrupts or blocks in an uninterruptible operation, `close()` can wait a very long time, even indefinitely. This is part of the lifetime guarantee: the scope does not allow child threads to silently outlive the parent task.

## 11. Implementing a Custom Joiner for Custom Policy Rules

Built-in Joiners are usually sufficient for most applications. If you need to collect both successes and failures simultaneously without cancelling the scope, you can create a custom Joiner.

JDK 25 Example:

```java
import java.util.List;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

record BatchOutcome<T>(
        List<T> successes,
        List<Throwable> failures
) {}

final class CollectingJoiner<T>
        implements Joiner<T, BatchOutcome<T>> {

    private final Queue<T> successes = new ConcurrentLinkedQueue<>();
    private final Queue<Throwable> failures =
            new ConcurrentLinkedQueue<>();

    @Override
    public boolean onComplete(Subtask<? extends T> subtask) {
        switch (subtask.state()) {
            case SUCCESS -> successes.add(subtask.get());
            case FAILED -> failures.add(subtask.exception());
            case UNAVAILABLE -> {
                // Not a normal completion state.
            }
        }

        // false: do not cancel scope; keep waiting for other subtasks.
        return false;
    }

    @Override
    public BatchOutcome<T> result() {
        return new BatchOutcome<>(
                List.copyOf(successes),
                List.copyOf(failures));
    }
}
```

Usage:

```java
try (var scope = StructuredTaskScope.open(
        new CollectingJoiner<String>())) {

    scope.fork(() -> sourceA.fetch());
    scope.fork(() -> sourceB.fetch());
    scope.fork(() -> sourceC.fetch());

    BatchOutcome<String> outcome = scope.join();

    logSuccesses(outcome.successes());
    logFailures(outcome.failures());
}
```

Principles when implementing a custom Joiner:

- Create **a new instance per scope**; do not share a Joiner across multiple scopes.
- `onComplete` can be called concurrently from multiple threads; all shared state must be thread-safe.
- `onComplete` should focus on collecting status/results and deciding whether to cancel.
- `result()` produces the final outcome; do not put heavy business logic into Joiner.
- Do not call `onComplete` or `result()` directly from application code; the scope invokes them per its lifecycle.
- If a Joiner has a timeout policy, clearly define whether a timeout produces a result or an exception.

The example above uses thread-safe queues to avoid losing results when multiple subtasks complete simultaneously. Results are copied into immutable lists before returning to the owner.

## 12. Choosing a Policy for Real-World Problems

| Problem | Policy to Choose | Behavior on Failure |
|---|---|---|
| Detail page needs both user and order | `awaitAllSuccessfulOrThrow()` | One failure cancels remaining subtasks |
| Read multiple replicas of the same type, need all | `allSuccessfulOrThrow()` | One failure cancels the scope |
| Find first responding replica | `anySuccessfulResultOrThrow()` | Continues after first error; fails only if all sources fail |
| Report collecting multiple optional sources | `awaitAll()` or custom Joiner | Waits for all, manually aggregates each error |
| Check enough healthy nodes | `allUntil(predicate)` | Cancels when threshold is reached |
| Stop after two failures in a service group | `allUntil(predicate)` | Cancels when failure counter hits threshold |
| Accept only a specific error as fallback | Handle inside subtask | Handled error becomes a successful result |
| Require entire request to finish within deadline | Appropriate Joiner + scope timeout | Timeout cancels remaining subtasks |

### Quick Decision Flow

1. If missing one result fails the request: choose **all successful**.
2. If only one good result is needed: choose **any successful**.
3. If you need to know every source's success/failure: choose **await all** or a custom Joiner.
4. If there is a quorum/threshold: choose **allUntil** or a custom Joiner.
5. If an error is acceptable per business logic: convert it into an explicit result type right inside the subtask.
6. If there is a deadline: configure timeout on both the scope and underlying I/O clients.

## 13. JDK 25 and the Current Structured Concurrency API

This is the most important part to watch when applying Java 25 knowledge in projects upgrading their JDK.

### Version Status

| JDK | Structured Concurrency Status | JEP | Notes |
|---|---|---|---|
| JDK 25 | Fifth Preview | JEP 505 | `Joiner` examples in this article run against this API |
| JDK 26 | Sixth Preview | JEP 525 | Renamed Joiner, changed `allSuccessfulOrThrow` result type, adjusted configuration |
| JDK 27 | Seventh Preview | JEP 533 | Stronger exception typing, uses `ExecutionException`, removed `awaitAll()` |
| JDK 28 | Final API integrated into mainline | JEP 543 | Final API follows JDK 27 shape; JDK 28 GA not yet released at update milestone |

**JDK 25 requires preview flags** when compiling/running code using `StructuredTaskScope`:

```bash
javac --release 25 --enable-preview -d out src/*.java
java --enable-preview -cp out com.acme.Main
```

Enable preview only in project/build profiles meant for JDK 25. Do not add preview flags to applications that only use virtual threads or final `ScopedValue`.

### API Changes You Must Know When Moving to JDK 28

| JDK 25 API | Final API in JDK 28 | Meaning |
|---|---|---|
| `anySuccessfulResultOrThrow()` | `anySuccessfulOrThrow()` | Drops `Result` from Joiner name |
| `allSuccessfulOrThrow()` returns `Stream<Subtask<T>>` | Returns `List<T>` directly | Owner does not need to map `Subtask::get` |
| `awaitAll()` | Removed | Use `allUntil(_ -> false)` if you need to wait for all tasks and then inspect states |
| `StructuredTaskScope.FailedException` | `ExecutionException` with cause | Catching and error handling changed |
| `StructuredTaskScope<T,R>` | `StructuredTaskScope<T,R,R_X>` | Exception type of `join()` is declared explicitly |
| `Joiner<T,R>` | `Joiner<T,R,R_X>` | Joiner carries exception type |
| `open(Joiner, Function<Configuration,Configuration>)` | `open(Joiner, UnaryOperator<Configuration>)` | Config function uses `UnaryOperator` |
| `onTimeout()` in intermediate preview | `timeout()` | Timeout API standardized |
| All code uses preview flags | Final API, no preview flags needed | Applies only when using JDK 28 with JEP 543 integrated |

JDK 28 final example for all results of the same type:

```java
try (var scope = StructuredTaskScope.open(
        Joiner.<String>allSuccessfulOrThrow())) {

    scope.fork(() -> serviceA.fetch());
    scope.fork(() -> serviceB.fetch());

    // JDK 28: join returns List<String> directly.
    List<String> results = scope.join();
}
```

JDK 28 final example for the first successful result:

```java
try (var scope = StructuredTaskScope.open(
        Joiner.<Quote>anySuccessfulOrThrow())) {

    scope.fork(() -> supplierA.quote(productId));
    scope.fork(() -> supplierB.quote(productId));

    Quote quote = scope.join();
}
```

With JDK 28 final, `join()` can throw `ExecutionException`; the original exception is retrieved from `getCause()`. If migrating code from JDK 25, update catch clauses and Joiner names per the table above. Do not copy JDK 25 preview code and merely drop `--enable-preview`; that is not enough to migrate the API.

### Replacing awaitAll in the New API

JDK 25 has `Joiner.awaitAll()` to wait for all subtasks without cancelling/throwing on subtask failure. The new API uses `allUntil(_ -> false)`:

```java
try (var scope = StructuredTaskScope.open(
        Joiner.<String>allUntil(_ -> false))) {

    Subtask<String> first = scope.fork(() -> serviceA.fetch());
    Subtask<String> second = scope.fork(() -> serviceB.fetch());

    // JDK 28: List<Subtask<String>>, may contain SUCCESS/FAILED/UNAVAILABLE.
    List<Subtask<String>> tasks = scope.join();

    for (Subtask<String> task : tasks) {
        switch (task.state()) {
            case SUCCESS -> consume(task.get());
            case FAILED -> recordFailure(task.exception());
            case UNAVAILABLE -> recordCancelledOrUnfinished();
        }
    }
}
```

`allUntil(_ -> false)` does not cancel based on the predicate; the scope only ends when subtasks complete or another timeout/cancellation occurs. The result is a list of handles, allowing the owner to inspect each task's state.

## 14. Testing Success/Failure Policies

Do not test only the all-success case. A Joiner is only properly chosen when failure and cancellation cases behave correctly.

| Test Case | Behavior to Verify |
|---|---|
| All subtasks succeed | Joiner returns result of expected type and order |
| One subtask fails early | Fail-fast policy cancels remaining subtasks |
| One subtask fails but other tasks remain useful | Await-all policy still waits and collects remaining results |
| One source succeeds, others are slow | Any-success returns result and sends interrupt to remaining sources |
| All sources fail | Any-success throws exception with cause from a subtask failure |
| No tasks forked | Any-success handles `NoSuchElementException` per contract |
| Failure/quorum threshold reached | `allUntil` cancels scope on selected condition |
| Task times out | Scope cancels incomplete tasks; owner distinguishes timeout from business error |
| Owner interrupted in join | Interrupt propagated per contract; scope still closes child threads |
| Task ignores interrupt | Test verifies close can wait long; fix task/client so cancellation works |

### Checking Subtask Status

After Joiner finishes, inspect state before retrieving results:

```java
switch (task.state()) {
    case SUCCESS -> {
        var value = task.get();
        use(value);
    }
    case FAILED -> {
        Throwable failure = task.exception();
        logFailure(failure);
    }
    case UNAVAILABLE -> {
        logCancelledOrNotStarted();
    }
}
```

Do not write helpers that blindly call `get()` and catch `IllegalStateException` to guess the state. Use `state()`; it makes explicit which outcomes can actually be read.

### Testing Cooperative Cancellation

Inside subtasks, use timeout-aware I/O APIs, respond to interrupts, and release resources in `finally`:

```java
static Result fetchRemote() throws IOException, InterruptedException {
    try {
        return httpClient.fetch();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw e;
    }
}
```

Tests must verify that no background requests continue writing data after the scope has returned an outcome. Especially for write operations or external system calls, use idempotency and compensation mechanisms.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using default Joiner when partial results are acceptable | One error cancels all remaining subtasks | Choose await-all/partial-result policy |
| Using any-success for write operations with side effects | Multiple commands may have executed before interruption | Use only for safely cancellable operations; design idempotency |
| Using all-success when only one source is needed | Unnecessary waiting, increased latency | Choose any-success |
| Using await-all without checking state | Missed failures and unavailable states | Check `SUCCESS`, `FAILED`, `UNAVAILABLE` |
| Calling `get()` before join or when state is not SUCCESS | `IllegalStateException` | Join first, check state, then read |
| Calling `exception()` when state is not FAILED | `IllegalStateException` | Check state first |
| Using unsynchronized counter in predicate | Race condition, cancelling at wrong threshold | Atomic or synchronization |
| Joiner with mutable state that is not thread-safe | Lost results or inconsistent cancellation | Use concurrent queues/atomics/concurrent data structures |
| Sharing one Joiner across multiple scopes | Mixes states across requests | Create a new Joiner for each scope |
| Catching all exceptions and returning default result | Hides system errors | Fall back only on well-defined business exceptions |
| Swallowing interrupt | Task does not stop after cancellation | Let interrupt propagate or restore interrupt status |
| Thinking close() forcibly terminates threads | Scope hangs when child does not cooperate | Use timeout/cancellation-aware I/O |
| Using JDK 25 API names on JDK 28 | Fails to compile or catches wrong exception | Migrate according to API version table |
| Assuming JDK 25 StructuredTaskScope is final | Depends on a preview API that already changed | Document toolchain/version and upgrade plan |

## 16. Checklist for Choosing a Joiner for a Use Case

- [ ] Clearly identified which results are required and which are optional.
- [ ] Chosen between all-success, any-success, await-all, or conditional cancellation.
- [ ] Decided which subtask failures should cancel remaining subtasks.
- [ ] Decided which failures should become fallback results inside the subtask.
- [ ] Checked `Subtask.state()` before `get()`/`exception()`.
- [ ] Defined how to handle `UNAVAILABLE`.
- [ ] Designed timeouts and cancellation for I/O calls.
- [ ] Subtasks can respond to interrupts.
- [ ] Custom predicate/Joiner is thread-safe.
- [ ] Joiner is created fresh per scope.
- [ ] Tested all-succeed, single-failure, multiple-failure, timeout, and interrupt cases.
- [ ] Identified target JDK and exact API version.
- [ ] If moving to JDK 28, updated `FailedException`, Joiner names, result types, and `awaitAll()`.

## 17. Official References

1. [Java SE 25 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): scope lifecycle, fork/join/close, exception handling, timeout, and cancellation.
2. [Java SE 25 — StructuredTaskScope.Joiner API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): policies `allSuccessfulOrThrow`, `anySuccessfulResultOrThrow`, `awaitAllSuccessfulOrThrow`, `awaitAll`, `allUntil`.
3. [Java SE 25 — StructuredTaskScope.Subtask API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): `state()`, `get()`, `exception()`.
4. [Java SE 25 — Structured Concurrency guide](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): practical examples and how to choose a Joiner.
5. [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): API introduced in JDK 25 and changes from previous previews.
6. [Java SE 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): seventh preview API, `ExecutionException`, cancellation, and new Joiners.
7. [Java SE 27 — StructuredTaskScope.Joiner API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `R_X` exception type, Joiners, and timeout policy.
8. [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): API changes in JDK 27.
9. [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): API changes in JDK 26.
10. [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543): finalizing Structured Concurrency in JDK 28.
11. [OpenJDK — JEP 543 integration review](https://www.mail-archive.com/core-libs-dev@openjdk.org/msg75715.html): confirmation of removing preview annotations and updating `@since` for JDK 28.
12. [OpenJDK — JDK 28 StructuredTaskScope API](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.html): final API in the developing JDK 28 branch; verify the exact EA build when testing.

**Key takeaway:** Joiner is where completion rules are chosen: needing all, needing one successful result, collecting all statuses, or cancelling at a threshold. Let Joiner decide cancellation, let the owner inspect and aggregate the outcome, and ensure each subtask cooperates with interrupts. When using JDK 25, remember the API is in its fifth preview; when upgrading to JDK 28, migrate to the final API's Joiner names, result types, and exceptions instead of merely removing the preview flag.
