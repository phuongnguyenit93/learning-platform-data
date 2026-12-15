# Strategies for Waiting for All Results, Failing Fast, and Obtaining a Suitable Successful Result

## 1. Choosing a Policy Based on Work Completion Criteria

Structured Concurrency groups related tasks into a scope with a shared owner and lifecycle. When splitting a unit of work into multiple subtasks, you must define **how many results and what kinds of results are sufficient to conclude the parent task**.

There are three common requirements:

1. Collect the outcomes of every task, including failed ones.
2. Require all mandatory tasks to succeed; if any error occurs, conclude failure early.
3. Require only one successful result that satisfies business criteria; remaining candidates can be cancelled.

This knowledge remains useful when learning features introduced in Java 22. However, Structured Concurrency in Java 22 is a preview API; the API continued to evolve. **The examples in this article use JDK 27**, where the feature is still in its seventh preview as of the reference date 2026-11-25. Do not mix these examples with older preview syntax or compile them with JDK 22. See [Java 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) and [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html).

In JDK 27, open a scope with `StructuredTaskScope.open(...)` and choose a policy via a `Joiner`. This article focuses on decision-making and the corresponding modern API, rather than teaching preview forms that have already been replaced.

## 2. Comparing the Three Strategies

| Strategy | Wait Until When? | Encountering a Failed Task | Already Have One Successful Result | Example Requirement |
| --- | --- | --- | --- | --- |
| Wait for all outcomes | All tasks have finished, unless cancelled or time budget expires | Record failure and continue waiting for other tasks | Still wait for remaining results | Multi-service status report |
| Fail fast | All succeed or one failure occurs that suffices to conclude | Cancel work no longer needed | Not enough if mandatory data remains | Combining mandatory profile and inventory |
| One suitable success | One result meets requirements or no candidate can still succeed | Continue waiting for other candidates | Can cancel remaining tasks if result meets requirements | Reading from equivalent replicas |

Key mappings in **JDK 27**:

| API Requirement | Joiner | Value of `join()` |
| --- | --- | --- |
| Collect all outcomes without stopping on one failed task | `Joiner.<T>allUntil(task -> false)` | `List<Subtask<T>>` to inspect each state |
| All succeed, obtain list of same-typed results | `Joiner.<T>allSuccessfulOrThrow()` | `List<T>` |
| All succeed, keep individual result handles | `Joiner.awaitAllSuccessfulOrThrow()` | `null`; read `Subtask` handles after join succeeds |
| Only one success needed | `Joiner.<T>anySuccessfulOrThrow()` | One result of type `T` |

The [Java 27 Joiner specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) is the reference for method names and return types. In particular, `allSuccessfulOrThrow()` in this article returns a list of values, not the return type from earlier preview rounds.

### 2.1. Same Task Set, Different Policies Yield Different Conclusions

Suppose tasks start around the same time and unfold as follows:

```text
A: after ~40 ms  -> fails
B: after ~100 ms -> succeeds
C: after ~300 ms -> succeeds
```

- **Wait for all outcomes:** needs all three outcomes, so it continues until C completes.
- **Fail fast:** A's failure suffices to conclude failure, so B and C are requested to cancel.
- **One suitable success:** A's failure does not decide the overall result yet; continues waiting for B or C to meet requirements.

These timestamps only illustrate decision conditions, not real latency guarantees. Execution scheduling, cleanup time, and whether tasks respond to cancellation all affect when the method returns.

## 3. Waiting for All Outcomes: Preserving Both Data and Failure Info

This strategy fits when each task contributes independent information. For instance, an operations page needs to display the status of three services. One failing service is still useful report data; that error does not render the other two results meaningless.

In this article's example, `allUntil(task -> false)` uses a predicate that always returns `false`, so it does not request cancellation for any individual outcome. When there is no timeout or external cancellation, the scope waits for the tasks to finish and returns the list of handles.

After `join()`, read each handle by state:

| State | Handling |
| --- | --- |
| `SUCCESS` | Retrieve value with `get()` |
| `FAILED` | Retrieve error with `exception()` |
| `UNAVAILABLE` | No result or error to read; must be handled separately |

`get()` is not a waiting command equivalent to `Future.get()`. In scope-owner code, join first and only read values in the succeeded state. See [Subtask contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

This collection approach lets the application decide afterward:

- Return a full report including failed entries.
- Return partial data alongside a list of unavailable sources.
- Conclude failure if the number of successful results falls below a threshold.

Do not convert every error into an empty list and call it a success. “Source has no data” and “could not read source” may require two different presentations.

### 3.1. Waiting for Completion Differs from Requiring All to Succeed

The name `allSuccessfulOrThrow()` expresses the requirement that every task succeed. When one task fails, that policy does not continue waiting to collect all remaining error details.

Conversely, the collect-all-outcomes strategy must retain failures as part of each task's information. A handle list having all elements does not imply that all elements carry a successful value.

## 4. Fail Fast: Used When Missing One Mandatory Part Makes the Overall Result Meaningless

Suppose you need to load customer profile and inventory to build a response requiring both parts. When loading inventory fails, continuing to wait for the profile cannot produce a valid response under this contract.

The appropriate policy is:

```text
all tasks succeed -> return aggregated result
any mandatory task fails -> conclude error, request cancellation of the rest
```

If tasks return the same data type, use `allSuccessfulOrThrow()` to get the list of values directly. If they return different types, use the default policy of `StructuredTaskScope.open()`, retain each handle, call `join()`, and build the composite object from the succeeded handles.

Code-shaped example, assuming `loadProfile()`, `loadStock()`, and type `PageData` belong to the application:

```java
try (var scope = StructuredTaskScope.open()) {
    var profile = scope.fork(() -> loadProfile());
    var stock = scope.fork(() -> loadStock());

    scope.join();

    return new PageData(profile.get(), stock.get());
}
```

With the JDK 27 default policy, `join()` throws `ExecutionException` if a task fails, with the task's error as the cause. See [StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

### 4.1. This Policy Is Correct Only When Tasks Are Truly Mandatory

If product recommendations are optional, cancelling the entire request because the recommendation service fails may violate the business objective.

In that case, you can:

- Put mandatory tasks into a group requiring all to succeed.
- Model the optional task's outcome as separate data, including errors or missing data.
- Aggregate the optional part under an explicit time budget.

Classifying tasks as mandatory or optional must come from the response contract. Concurrency method names do not decide this on their own.

### 4.2. Fail Fast Does Not Collect All Errors

When the first error suffices to stop, other tasks may not have finished or even started executing yet. Do not assume the final exception contains every error across all tasks.

If the goal is reporting all independent failures, choose the wait-for-all-outcomes strategy from the outset.

## 5. One Suitable Successful Result: Early Error Is Not Overall Failure

This strategy fits when multiple tasks are alternative ways to retrieve the same kind of information, and one acceptable result is sufficient.

For example, three search sources can each return a usable result. When one source fails, the other two can still succeed.

Distinguish three milestones:

| Milestone | Meaning |
| --- | --- |
| First to finish | Could be an exception |
| First accepted success | Task returns normally and satisfies application criteria |
| Best result | Requires comparing multiple candidates against optimization criteria |

`anySuccessfulOrThrow()` serves the need for a single success. It does not automatically rank quality or guarantee picking sources in declaration order.

### 5.1. Define “Suitable” Before Letting a Task Count as a Success

Suppose one source responds very quickly but its result has a quality score below threshold. If the task still returns normally, a single-success policy may pick that result immediately.

One way to organize this is checking the result **inside the task**, before returning:

```text
call source -> validate data -> meets criteria then return
                             -> fails criteria then report no valid candidate
```

Checks can include non-empty data, matching version, matching request context, or meeting a quality threshold. If the API can return `null`, handle it explicitly; returning `null` normally does not automatically count as task failure.

The example in the next section uses an exception to reject below-threshold candidates. That is a convention of the example. If “no candidate” is a frequent outcome, model it as data and use `allUntil` with a predicate checking for suitable results. Afterward, the coordinator still has to pick one qualifying successful handle and handle the case of no candidates.

A predicate used in `allUntil` must be safe under concurrent invocation. Avoid mutating a shared `ArrayList` or plain counter from the predicate.

### 5.2. Having One Success Does Not Mean Optimal

If you only need a score of 80 or higher, a candidate scoring 85 may suffice to conclude and cancel a candidate computing a score of 95.

If the contract requires the highest score across all sources, you cannot use the arrival of one valid result to claim optimality. In that case, collect enough results to compare, or establish another stopping condition proving no remaining candidate can do better.

When all candidates fail, the single-success policy must report an error. When no tasks are forked, JDK 27 reports `ExecutionException` with cause `NoSuchElementException`; the application can also check for an empty source list before opening the scope.

## 6. Complete Example in JDK 27

Save as `PoliciesDemo.java` if you want to practice. The code uses `Thread.sleep` to simulate latency and does not access real services.

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class PoliciesDemo {
    record SearchHit(String source, int score, String text) {}

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        System.out.println("EVERY_OUTCOME = " + collectEveryOutcome());
        System.out.println("ALL_REQUIRED = " + allRequired(false));
        System.out.println("ONE_ACCEPTABLE = " + firstAcceptable());
    }

    static List<String> collectEveryOutcome() throws InterruptedException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allUntil(task -> false))) {
            scope.fork(() -> remote("service-a", 80, false));
            scope.fork(() -> remote("service-b", 30, true));
            scope.fork(() -> remote("service-c", 140, false));

            return scope.join().stream()
                    .map(task -> switch (task.state()) {
                        case SUCCESS -> "SUCCESS: " + task.get();
                        case FAILED -> "FAILED: "
                                + task.exception().getMessage();
                        case UNAVAILABLE -> "UNAVAILABLE";
                    })
                    .toList();
        }
    }

    static List<String> allRequired(boolean inventoryFails)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {
            scope.fork(() -> remote("profile", 80, false));
            scope.fork(() -> remote("inventory", 40, inventoryFails));
            scope.fork(() -> remote("pricing", 160, false));

            return scope.join();
        }
    }

    static SearchHit firstAcceptable()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<SearchHit>anySuccessfulOrThrow())) {
            scope.fork(() -> checkedHit("fast-low-quality", 30, 55));
            scope.fork(() -> checkedHit("source-b", 100, 85));
            scope.fork(() -> checkedHit("source-c", 200, 95));

            return scope.join();
        }
    }

    static String remote(String name, long delayMillis, boolean fail)
            throws InterruptedException {
        Thread.sleep(delayMillis);
        if (fail) {
            throw new IllegalStateException(name + " unavailable");
        }
        return name + "-data";
    }

    static SearchHit checkedHit(String source, long delayMillis, int score)
            throws InterruptedException {
        Thread.sleep(delayMillis);
        var hit = new SearchHit(source, score, "data-from-" + source);
        if (hit.score() < 80 || hit.text().isBlank()) {
            throw new IllegalStateException(source + " not acceptable");
        }
        return hit;
    }
}
```

Compile and run with the **exact JDK 27 toolchain**:

```shell
javac --enable-preview --release 27 PoliciesDemo.java
java --enable-preview PoliciesDemo
```

Preview must be enabled at both steps. The scope of preview usage is noted in [Java 27's Structured Concurrency guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

Expected characteristics:

- `EVERY_OUTCOME` contains two succeeded items and one failed item, in fork order.
- `ALL_REQUIRED` contains three values when `inventoryFails` is `false`.
- `ONE_ACCEPTABLE` returns only a `SearchHit` with a score of at least 80. The 55-score source is rejected even though it typically finishes earliest.
- Due to real execution scheduling, do not use simulated delays to assert that a particular source always wins. Nor does the selected result necessarily have the highest score.

If the call is changed to `allRequired(true)`, the all-must-succeed policy reports an error. In the current `main`, the exception propagates outward so the subsequent line does not run.

The lists in the example serve for illustration. In real reports, store source name, state, data, and error using structured data types rather than merely concatenating strings.

## 7. Distinguishing Decision Time from Stopping All Tasks

A common misconception is thinking “fail fast” or “early result” always causes the method to return immediately.

The lifecycle should be viewed in two parts:

```text
fork tasks
      |
      v
join reaches a conclusion per policy
      |
      v
close waits for task threads to finish
      |
      v
method exits try-with-resources
```

When a scope is cancelled, incomplete tasks are requested to stop via interruption. `close()` still waits for threads to finish. Therefore, if a task ignores interruption or blocks in an uninterruptible operation, cleanup can take a long time even after a conclusion is reached.

That is why both the policy and task stopping behavior matter; see [the `close()` contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#close()).

### 7.1. Cancellation Is a Cooperative Mechanism

In the example, `Thread.sleep` throws `InterruptedException` when interrupted, and the methods let the exception propagate. This allows a task to exit when the scope no longer needs it.

For long computational loops, task code should include appropriate interruption check points. When catching `InterruptedException`, usually propagate it; if switching to other handling, restore the interrupted status per the enclosing layer's contract. See [Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html#interruption).

Do not catch interruption and continue working as if no cancellation request occurred.

### 7.2. Cancellation Does Not Undo Side Effects

If a task has already sent a write command to an external system, interrupting the Java thread does not prove the command was retracted.

Therefore, racing multiple sources works best for interchangeable operations with clear cancellation semantics. For writes, analyze idempotency/duplication and the target system's guarantees. A task scope policy does not create a distributed transaction.

## 8. Adding a Time Budget While Preserving the Policy

All three strategies must answer: if a source never responds, how long do we wait?

JDK 27 allows configuring a timeout when opening the scope. The following example is a snippet placed in a method of `PoliciesDemo` declaring `throws InterruptedException, ExecutionException`, alongside the imports already present:

```java
try (var scope = StructuredTaskScope.open(
        Joiner.<String>allSuccessfulOrThrow(),
        config -> config.withTimeout(
                java.time.Duration.ofMillis(300)))) {
    scope.fork(() -> remote("profile", 80, false));
    scope.fork(() -> remote("inventory", 1_000, false));

    List<String> results = scope.join();
    return results;
}
```

The timeout starts counting when the scope opens, not only when `join()` is called. It can be configured from the request's remaining time budget; see [`Configuration.withTimeout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html#withTimeout(java.time.Duration)) and the scope specification.

Timeout handling depends on the policy:

| JDK 27 Policy Used in This Article | When Timeout Cancels the Scope |
| --- | --- |
| `allSuccessfulOrThrow()` | Throws `ExecutionException` with cause `CancelledByTimeoutException` |
| `anySuccessfulOrThrow()` | Also throws timeout error if no success has concluded yet |
| `allUntil(task -> false)` | Returns handle list, possibly containing `UNAVAILABLE`; does not throw solely due to timeout |

`CancelledByTimeoutException` describes cancellation due to timeout expiration; see [the exception specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.CancelledByTimeoutException.html).

With the collect-outcomes strategy, distinguish “every task produced a result” from “waiting timed out”. `UNAVAILABLE` can appear when a task did not complete, was forked after the scope was cancelled, or finished after cancellation time. It is not a succeeded value and does not automatically provide a task exception; see [`Subtask.State`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html).

A scope timeout also does not guarantee the entire method ends right at that mark, because `close()` still waits for tasks to stop. Pair the total budget with timeouts and cancellation mechanisms supported by the underlying calls.

## 9. How to Choose in an Application

Start with a complete sentence describing the sufficiency condition:

- “I need to know each source's outcome to build a report.”
- “I need all mandatory parts to produce a valid response.”
- “I only need one candidate meeting the defined criteria.”

Then determine stopping conditions, data to retain, and error reporting:

| Question | Decision Needed |
| --- | --- |
| Does one source error render the overall result meaningless? | If yes, consider fail fast; otherwise keep outcomes or wait for other candidates |
| Do tasks complement each other or substitute for each other? | Complementary usually needs multiple results; substitutable may need only one |
| Is a normal return value good enough on its own? | If not, add acceptance checks before concluding |
| Do you need the best result or a vote threshold? | Needs comparison rules or a quorum policy |
| Do you need to retain all errors for diagnostics? | Collect each outcome rather than relying solely on the first error |
| When time expires, is returning partial data allowed? | Define how to handle items without results |
| Do tasks stop when cancelled? | Verify interruption, I/O, and cleanup contracts |

A requirement like “at least two out of three sources agree” is a quorum policy, not single-success. A requirement like “pick the best result before deadline” also needs its own evaluation rule. When using a custom predicate or `Joiner`, shared coordinator state must be designed for concurrent access.

Every strategy must preserve the lifecycle structure: open scope, fork, join, process outcomes, and close scope. The difference lies in the sufficiency condition to conclude and the information retained for the caller.
