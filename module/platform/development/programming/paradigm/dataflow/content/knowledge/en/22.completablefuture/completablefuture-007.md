# anyOf and the Semantics of First Completion

## Learning Objectives

After this lesson, learners will be able to:

- Explain accurately how `CompletableFuture.anyOf` selects a result when one of several futures completes.
- Distinguish normal completion, exceptional completion, and cancellation in a race.
- Understand the `CompletableFuture<Object>` return type and how to narrow it safely to a specific type.
- Compare `anyOf` with `allOf`, `thenCombine`, and `applyToEither`.
- Handle empty input lists and nearly simultaneous completions of multiple futures.
- Design races across caches, replicas, primary services, and fallback services.
- Distinguish a first-completed strategy from a first-successful strategy.
- Manage timeouts, losing tasks, cancellation, and resources after a race finishes.
- Control exceptions and observe which source won in an asynchronous pipeline.
- Implement Java 17 examples for `anyOf`, first-success, and fallbacks.

In **Dataflow Programming**, a step may have multiple alternative sources of results. For example, data might come from a cache or a database replica; a request could be sent to two redundant services; a task might race against a deadline. When only the first response is needed, waiting for every branch adds unnecessary latency.

`CompletableFuture.anyOf` provides a race-style combinator: the combined future completes as soon as any one of the input futures completes. However, "completes" is broader than "succeeds." A future can complete normally, exceptionally, or by cancellation. If the first future completes with an exception, the `anyOf` result can also complete exceptionally even if another future would succeed later.

Therefore, choose the right semantics before using the API:

- **First completed:** accepts the very first completion outcome, whether success or failure.
- **First successful:** ignores transient failures and waits for a successful result; fails only when all candidates fail.
- **All completed:** waits for all candidates to complete to aggregate their results.

`anyOf` implements the first case. The other two require different coordination.

## 1. anyOf Is a Race Between Futures

`anyOf` is a static method accepting one or more `CompletableFuture` instances and returning `CompletableFuture<Object>`:

```java
CompletableFuture<Object> winner =
    CompletableFuture.anyOf(first, second, third);
```

When an input future completes, the combined future completes with that future's outcome:

- If the winning future completes normally, `anyOf` completes normally with the same value.
- If the winning future completes exceptionally, `anyOf` completes exceptionally.
- If the winning future is cancelled, `anyOf` completes exceptionally with a cancellation outcome.

The remaining futures do not need to finish for `anyOf` to return a result.

### 1.1. Two Data Sources Example

Suppose two sources return the same `String` type:

```java
CompletableFuture<String> cacheResult = readFromCacheAsync();
CompletableFuture<String> replicaResult = readFromReplicaAsync();

CompletableFuture<Object> first =
    CompletableFuture.anyOf(cacheResult, replicaResult);

CompletableFuture<String> value =
    first.thenApply(String.class::cast);
```

If cache completes first, `value` receives data from cache. If replica completes first, `value` receives data from replica.

Casting here is safe only when every future passed to `anyOf` produces a result compatible with `String`. If futures return different types, use a common result type that distinguishes the source, such as a record or sealed interface.

### 1.2. The First Result Is Not Necessarily the Best Result

Suppose:

- Cache responds in 5 ms, yet the data may be stale.
- Replica responds in 20 ms with more recent updates.
- Primary database responds in 50 ms and is the authoritative source.

`anyOf` cares only which future finishes first. It knows nothing about freshness, reliability, priority, or data quality. If you need the latest data or an authoritative source, attach versions/timestamps to results and build an explicit selection policy.

### 1.3. No Ordering Guarantee by Input Array Position

Parameter order is not priority order. When multiple futures finish nearly simultaneously, do not rely on first-in-array position to determine the winner. The outcome depends on the actual completion race and runtime scheduling.

If the domain requires priority, model priority explicitly rather than relying on `anyOf`.

## 2. Normal Completion, Exceptional Completion, and Cancellation

`CompletableFuture` has three key terminal states:

| State | Example | `anyOf` Outcome |
| --- | --- | --- |
| Normal completion | `complete("value")` | Completes normally with `"value"` |
| Exceptional completion | `completeExceptionally(error)` | Completes exceptionally |
| Cancellation | `cancel(true)` | Completes exceptionally with cancellation outcome |

### 2.1. The First Failing Future Can Win

Example:

```java
CompletableFuture<String> primary =
    CompletableFuture.failedFuture(
        new IllegalStateException("Primary unavailable")
    );

CompletableFuture<String> fallback = new CompletableFuture<>();

CompletableFuture<Object> race =
    CompletableFuture.anyOf(primary, fallback);

try {
    System.out.println(race.join());
} catch (java.util.concurrent.CompletionException error) {
    System.out.println("Race failed: " + error.getCause());
}
```

`primary` is already exceptional before `anyOf` is created, so `race` completes exceptionally. Even if `fallback` succeeds later, `race` does not revert to pending or replace its finalized result.

This is a frequent bug when using `anyOf` for failover. If the requirement is "pick the first successful result," a single failure must not terminate the race.

### 2.2. Cancellation Is Also a Completion

If an input future is cancelled before others finish, cancellation can become the outcome of `anyOf`. Callers must distinguish:

- One candidate task was cancelled.
- The entire race was cancelled.
- The caller stopped waiting while source tasks kept running.

These three situations are not equivalent. `anyOf` does not define application cancellation policies on its own.

### 2.3. Observing Outcomes with handle

`handle` receives both value and error, making it suitable for unifying normal and exceptional outcomes into one data type:

```java
record Attempt<T>(T value, Throwable error) {
    boolean succeeded() {
        return error == null;
    }
}

CompletableFuture<Attempt<String>> observed =
    requestFuture.handle(Attempt::new);
```

Once errors are converted into normal data, downstream steps can log which source failed, classify retryable vs. permanent failures, and decide how to proceed.

## 3. Why Is the Return Type CompletableFuture<Object>?

`anyOf` accepts `CompletableFuture<?>...`, so inputs can carry different types. There is no single type `T` the compiler can infer for all results.

Example:

```java
CompletableFuture<String> cache = readCache();
CompletableFuture<Integer> replicaVersion = readVersion();

CompletableFuture<Object> first =
    CompletableFuture.anyOf(cache, replicaVersion);
```

The result could be a `String` or an `Integer`. The `Object` type accurately reflects this.

### 3.1. Do Not Cast Blindly

The following code can throw `ClassCastException`:

```java
String value = (String) first.join();
```

If `replicaVersion` wins, the value is an `Integer`. Use one of these patterns:

- Ensure all futures return the same result type.
- Wrap results in a common record or sealed interface.
- Use `instanceof` to branch by runtime type.

### 3.2. Normalizing Results with a Record

A shared result type preserves source and metadata:

```java
record CandidateResult(
    String source,
    String value,
    long version
) {}

CompletableFuture<CandidateResult> cache =
    readCache().thenApply(value ->
        new CandidateResult("cache", value.text(), value.version())
    );

CompletableFuture<CandidateResult> replica =
    readReplica().thenApply(value ->
        new CandidateResult("replica", value.text(), value.version())
    );

CompletableFuture<Object> rawWinner =
    CompletableFuture.anyOf(cache, replica);

CompletableFuture<CandidateResult> winner =
    rawWinner.thenApply(CandidateResult.class::cast);
```

Callers now know which source won and which version arrived. In real applications, verify freshness before treating the result as eligible for use.

### 3.3. Null Values

A future can complete normally with `null`. `anyOf` still counts that as normal completion. If `null` is not a valid business result, validate and convert it into an error or an explicit `Optional`/result type before racing.

## 4. How Does anyOf Differ from allOf?

These two methods have opposite goals:

| Characteristic | `anyOf` | `allOf` |
| --- | --- | --- |
| Completion condition | Any one input completes | All inputs complete |
| Return type | `CompletableFuture<Object>` | `CompletableFuture<Void>` |
| Result | Value of winning future or exceptional outcome | Does not return a collection of results |
| Use cases | Races, first-completed, timeout races | Barriers, waiting for multiple branches, joining all |
| Remaining inputs | Not awaited | Must finish before `allOf` completes |

### 4.1. anyOf for Races

```java
CompletableFuture<Object> first =
    CompletableFuture.anyOf(cacheRead, remoteRead);
```

Fits when only the first completion is needed.

### 4.2. allOf for Barriers

```java
CompletableFuture<Void> all =
    CompletableFuture.allOf(price, tax, inventory);

CompletableFuture<OrderView> view = all.thenApply(ignored ->
    new OrderView(price.join(), tax.join(), inventory.join())
);
```

`thenApply` runs only when `all` completes normally. At that point, input futures are already complete and `join` reads their values without further waiting.

`allOf` does not collect results automatically. Callers keep individual futures to read typed results.

### 4.3. allOf Is Not Fail-Fast in the Sense of Stopping Tasks

`allOf` completes when all input futures complete; if any input is exceptional, the aggregate result is also exceptional. It does not cancel remaining futures when one fails.

To stop remaining work upon a branch failure, implement a dedicated cancellation policy and ensure underlying tasks actually support stopping.

## 5. Comparing anyOf with applyToEither and thenCombine

These APIs look similar on the surface yet express different composition patterns.

| API | Purpose | Result Type |
| --- | --- | --- |
| `anyOf(a, b, ...)` | Completes on the first completion among multiple futures | `Object` |
| `applyToEither(other, fn)` | Combines two same-typed stages and applies a function according to either-stage semantics | `U` |
| `thenCombine(other, fn)` | Waits for both stages to produce values and combines them | `U` |
| `allOf(a, b, ...)` | Waits for all stages to complete | `Void` |

### 5.1. applyToEither

`applyToEither` fits when two `CompletionStage` instances share the same result type and you want to apply a function using either-stage semantics:

```java
CompletableFuture<String> cache = readCache();
CompletableFuture<String> replica = readReplica();

CompletableFuture<Integer> length =
    cache.applyToEither(replica, String::length);
```

The result type remains strongly typed rather than `Object`. However, exception propagation for either-stages must be understood per the `CompletionStage`/`CompletableFuture` contract. Do not use `applyToEither` as a general first-success utility without designing the error policy of both sources.

### 5.2. thenCombine

`thenCombine` does not race for one result. It requires both results:

```java
CompletableFuture<OrderView> view =
    customerFuture.thenCombine(
        pricingFuture,
        (customer, pricing) -> new OrderView(customer, pricing)
    );
```

Use `thenCombine` when both branches are required to produce the final output.

### 5.3. Choosing an API by Business Question

- "Which source finishes first?" -> `anyOf`.
- "Are both results needed to build a view?" -> `thenCombine`.
- "Must all branches finish before proceeding?" -> `allOf`.
- "Two same-typed stages needing either-stage composition?" -> `applyToEither`.
- "Wait for the first successful result while ignoring transient errors?" -> build an explicit first-success policy.

## 6. Empty Input Case

`anyOf` accepts varargs. When invoked with zero futures:

```java
CompletableFuture<Object> never =
    CompletableFuture.anyOf();
```

The result is an incomplete `CompletableFuture`. It does not return `null`, does not throw immediately, and has no input that can ever complete it.

This is rarely useful in applications. If a candidate list could be empty, check beforehand:

```java
static CompletableFuture<Object> race(
    CompletableFuture<?>... candidates
) {
    if (candidates.length == 0) {
        return CompletableFuture.failedFuture(
            new IllegalArgumentException("At least one candidate is required")
        );
    }
    return CompletableFuture.anyOf(candidates);
}
```

`allOf` with an empty array has different semantics: it returns a normally completed future. Do not assume `anyOf` and `allOf` handle empty sets identically.

## 7. First-Completed and First-Successful Are Distinct Policies

### 7.1. First-Completed

First-completed stops as soon as any candidate terminates:

- Success -> use value.
- Failure -> race fails.
- Cancelled -> race carries cancellation outcome.

These are the semantics of `anyOf`.

### 7.2. First-Successful

First-successful keeps waiting after a failure because another candidate might succeed later:

1. Attach a callback to each candidate.
2. If a candidate succeeds, try completing the shared result with that value.
3. If a candidate fails, record the failure and decrement the remaining candidate count.
4. Only when all candidates fail, complete the shared result exceptionally.
5. If the list is empty, return an input validation failure immediately.

One implementation:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicInteger;

static <T> CompletableFuture<T> firstSuccessful(
    List<CompletableFuture<T>> candidates
) {
    List<CompletableFuture<T>> inputs = List.copyOf(candidates);
    if (inputs.isEmpty()) {
        return CompletableFuture.failedFuture(
            new IllegalArgumentException("No candidates")
        );
    }

    CompletableFuture<T> result = new CompletableFuture<>();
    AtomicInteger failuresRemaining = new AtomicInteger(inputs.size());
    ConcurrentLinkedQueue<Throwable> failures = new ConcurrentLinkedQueue<>();

    for (CompletableFuture<T> candidate : inputs) {
        candidate.whenComplete((value, error) -> {
            if (error == null) {
                result.complete(value);
                return;
            }

            failures.add(unwrap(error));
            if (failuresRemaining.decrementAndGet() == 0) {
                List<Throwable> errors = new ArrayList<>(failures);
                Throwable first = errors.get(0);
                CompletionException aggregate =
                    new CompletionException("All candidates failed", first);

                for (int i = 1; i < errors.size(); i++) {
                    if (errors.get(i) != first) {
                        aggregate.addSuppressed(errors.get(i));
                    }
                }
                result.completeExceptionally(aggregate);
            }
        });
    }
    return result;
}

static Throwable unwrap(Throwable error) {
    if ((error instanceof CompletionException
            || error instanceof java.util.concurrent.ExecutionException)
            && error.getCause() != null) {
        return error.getCause();
    }
    return error;
}
```

This is a minimal orchestration example. Callbacks only update queues/atomic counters and complete the future; they perform no blocking I/O. If one candidate succeeds, remaining candidates continue running unless the application implements an explicit cancellation policy.

### 7.3. Cancelling Losing Candidates

Once a winner emerges, an application may want to save resources by stopping remaining candidates. Keep in mind:

- `anyOf` does not automatically cancel losing futures.
- Cancelling the combined future does not mean cancelling the input futures.
- `CompletableFuture.cancel(true)` does not guarantee interrupting or stopping background work that has already started.
- HTTP requests or database queries may still proceed on the server.

To stop actual work, adapters must support cancellation tokens, request aborts, or dedicated cancel APIs. Never assume cancelling a future rolls back side effects.

## 8. Timeouts and Fallbacks in a Race

A timeout can be thought of as a candidate completing with an error or a fallback value.

### 8.1. orTimeout on Race Results

```java
CompletableFuture<Object> race =
    CompletableFuture.anyOf(primary, replica)
        .orTimeout(800, java.util.concurrent.TimeUnit.MILLISECONDS);
```

If no candidate completes before the deadline, the `race` future completes exceptionally with `TimeoutException`.

`orTimeout` mutates the `CompletableFuture` it is invoked on and returns that same instance. If a future is shared elsewhere, adding a timeout can alter the outcome observed by other callers. When an isolated branch needs a timeout, copy first:

```java
CompletableFuture<String> timedView =
    original.copy().orTimeout(
        800,
        java.util.concurrent.TimeUnit.MILLISECONDS
    );
```

A race timeout does not automatically stop `primary` or `replica`. They can finish after the caller has already received `TimeoutException`.

### 8.2. completeOnTimeout

When a deadline should yield a normal fallback value:

```java
CompletableFuture<String> response =
    primary.copy().completeOnTimeout(
        "cached-default",
        800,
        java.util.concurrent.TimeUnit.MILLISECONDS
    );
```

Fallback values must be distinguishable from real data. Prefer records carrying source/status metadata over magic strings easily mistaken for real business results.

### 8.3. Timeout Does Not Prove Request Failure

If a request was sent to an external service, a timeout only means the caller did not receive completion in time. The server may have executed the operation. For write effects, retries require the same idempotency key or a query/reconciliation step.

## 9. Application Scenarios

### 9.1. Cache Race

Reading two cache replicas to reduce tail latency. Both must return the same type and share freshness semantics. If cache entries can go stale, check versions before returning results.

### 9.2. Replica Race

Reading multiple database replicas reduces latency, yet consistency requires attention. A faster replica may lag behind the latest write. "Fastest" does not always mean "most accurate."

### 9.3. Service Fallback

If the primary fails fast, a slower fallback might still succeed. Using `anyOf` directly can terminate with the primary's exception. For failover, use a first-success policy or sequential fallback via retry/fallback chains.

### 9.4. Hedged Requests

A request is sent to the primary first. If no response arrives after a short delay, a hedged request is sent to a replica. The first response wins to trim tail latency.

Hedging increases load because multiple requests represent one intent. Use it only when:

- The operation is read-only or idempotent.
- Hedging counts are bounded.
- An overall deadline exists.
- Losing requests can be cancelled or shed.
- Metrics track duplicated requests.

Never hedge non-idempotent payments/charges without durable deduplication protocols.

### 9.5. Deadline Race

You can include a future representing a deadline in a race. If the deadline completes before the work, callers receive a timeout. Source tasks still need separate lifecycle management.

## 10. Exceptions and Result Handling

### 10.1. join and get

`join`:

- Does not declare checked exceptions.
- When a future is exceptional, typically throws `CompletionException` wrapping the cause.

`get`:

- Declares checked `InterruptedException` and `ExecutionException`.
- Fits code that handles interrupts under blocking APIs.

In asynchronous pipelines, prefer composition (`exceptionally`, `handle`, `whenComplete`) over `join`/`get` between stages, because blocking occupies workers and risks deadlock in small executors.

### 10.2. exceptionally

`exceptionally` turns exceptional completion into a replacement value:

```java
CompletableFuture<String> safe =
    CompletableFuture.anyOf(cache, replica)
        .thenApply(String.class::cast)
        .exceptionally(error -> "temporary-unavailable");
```

This can fit display fallbacks, yet avoid turning every error into a default value if downstream needs to distinguish timeouts, cancellation, data errors, and system errors.

### 10.3. handle

`handle` receives both value and error:

```java
CompletableFuture<String> description =
    race.handle((value, error) -> {
        if (error != null) {
            return "Race failed: " + unwrap(error).getClass().getSimpleName();
        }
        return String.valueOf(value);
    });
```

`handle` is useful for mapping outcomes into a unified outcome type. Avoid leaking sensitive exception details into outputs or logs.

### 10.4. whenComplete

`whenComplete` observes outcomes to record metrics/logs or audits without intentionally altering the result value:

```java
race.whenComplete((value, error) -> {
    if (error == null) {
        metrics.recordWinner();
    } else {
        metrics.recordRaceFailure(unwrap(error));
    }
});
```

The `whenComplete` callback can still throw an exception, making the stage returned by `whenComplete` exceptional. Do not ignore the returned future if the callback might fail.

## 11. Java 17: Simulating anyOf with Cache and Replica

The following example manually completes two futures in sequence to observe the race winner:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class AnyOfDemo {
    record Candidate(String source, String value, long version) {}

    public static void main(String[] args) {
        CompletableFuture<Candidate> cache = new CompletableFuture<>();
        CompletableFuture<Candidate> replica = new CompletableFuture<>();

        CompletableFuture<Object> raw =
            CompletableFuture.anyOf(cache, replica);

        CompletableFuture<Candidate> winner =
            raw.thenApply(Candidate.class::cast);

        winner.whenComplete((candidate, error) -> {
            if (error == null) {
                System.out.println(
                    "Winner=" + candidate.source()
                        + ", value=" + candidate.value()
                        + ", version=" + candidate.version()
                );
            } else {
                System.out.println(
                    "Race failed: " + error.getCause()
                );
            }
        });

        // Simulate the cache response arriving first.
        cache.complete(new Candidate("cache", "order-482", 7));

        // This response arrives later and does not replace the winner.
        replica.complete(new Candidate("replica", "order-482", 8));

        System.out.println("Cache done = " + cache.isDone());
        System.out.println("Replica done = " + replica.isDone());
        System.out.println("Winner done = " + winner.isDone());
    }
}
```

Run with JDK 17 or later:

```bash
javac AnyOfDemo.java
java AnyOfDemo
```

Expected output:

```text
Winner=cache, value=order-482, version=7
Cache done = true
Replica done = true
Winner done = true
```

The example completes `cache` first explicitly so the outcome is deterministic. In real systems, whichever response arrives first depends on network, server load, and scheduling. Replica version 8 arriving later does not replace the already selected winner. When freshness matters, implement a version-comparison policy rather than taking first-completed blindly.

## 12. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Treating `anyOf` as first-success | First exception terminates the race | Use first-success orchestration |
| Assuming first element in array wins | Outcomes break under false assumptions | Treat races by actual completion |
| Casting `Object` to one type unchecked | `ClassCastException` | Standardize types or use tagged results |
| Forgetting empty input case | Future never completes | Validate list before calling |
| Thinking `anyOf` cancels losers | Requests keep running and consuming resources | Manage cancellation explicitly |
| Cancelling aggregate thinking sources cancel | Source work keeps running | Use adapter cancellation tokens/APIs |
| Treating timeout as request not executed | Side effects may occur twice | Idempotency and reconciliation |
| Racing cache while ignoring freshness | Returns stale data | Verify version/consistency |
| Racing non-idempotent payments | Double charging risk | Do not hedge or use durable idempotency |
| Blocking workers with `join` mid-stage | Starvation/deadlock in small pools | Use asynchronous composition |
| Swallowing all exceptions with default values | Hides system and data failures | Classify errors and preserve error context |
| Not measuring loser work | Duplicated load goes unseen | Track request counts, cancellations, and waste |

## 13. Observing and Operating Races

Measure:

| Metric | Meaning |
| --- | --- |
| `race_started_total` | Number of races created |
| `race_completed_total` | Number of races producing a result |
| `race_winner_total` | How often each source wins |
| `race_exception_total` | Number of races ending exceptionally |
| `race_timeout_total` | Number of races hitting deadline |
| `candidate_latency_seconds` | Latency per candidate |
| `loser_still_running` | Candidates still running after a winner emerges |
| `hedged_requests_total` | Extra hedged requests sent |
| `cancel_requested_total` | Cancellation requests issued to losers |
| `cancel_effective_total` | Tasks actually stopped per adapter |
| `fallback_success_total` | Successful fallbacks |

Avoid high-cardinality labels like request ID, user ID, or cache key. Use trace/correlation IDs to inspect an individual race and record winning source, candidate durations, outcomes, and remaining running requests.

### 13.1. Verifying Correctness

- Verify an exceptional candidate finishing before a normal candidate.
- Verify a cancelled candidate.
- Verify multiple candidates finishing nearly simultaneously.
- Verify empty inputs.
- Verify losing candidates still running after the winner finishes.
- Verify timeouts do not lose reconciliation capability.
- Verify freshness/version policies when sources return differing data.

## 14. Process for Choosing and Implementing anyOf

1. **Define the goal:** do you need first-completed, first-successful, or all-completed?
2. **Check error semantics:** should exceptions/cancellations be allowed to win the race?
3. **Standardize types:** do all candidates share one type or need a tagged result?
4. **Check input set:** could the candidate list be empty?
5. **Define freshness/priority policy:** is the fastest source always trustworthy enough?
6. **Set deadlines:** overall timeout and per-candidate timeouts.
7. **Manage losers:** continue, cancel, abort requests, or shed load?
8. **Protect side effects:** is the operation idempotent, or does it need deduplication?
9. **Choose executors:** avoid blocking continuations and bound concurrency.
10. **Design error handling:** `handle`, `exceptionally`, `whenComplete`, and error aggregation.
11. **Test races:** success, exception, cancellation, empty inputs, and simultaneous completions.
12. **Measure production:** winner distribution, tail latency, timeouts, and wasted work.

## 15. Practice Exercises

### Exercise 1: First-Completed

Given two futures:

- A completes exceptionally after 10 ms.
- B completes normally after 30 ms.

1. When does `anyOf` complete?
2. Is the `anyOf` outcome normal or exceptional?
3. Does B continue running?

### Exercise 2: Return Type

One future returns `String`, the other returns `Integer`.

1. What is the return type of `anyOf`?
2. Why is casting the result to `String` unsafe?
3. Propose a shared record to carry source and result.

### Exercise 3: Empty Input

A function receives a possibly empty candidate list.

1. What does `anyOf` return for zero inputs?
2. Why can that future stall a pipeline forever?
3. Design suitable handling for empty lists.

### Exercise 4: anyOf or allOf?

A report requires price, tax, and inventory. Another API only needs whichever cache or replica responds first.

1. Pick the API for the report.
2. Pick the API for the cache/replica race.
3. Why does `allOf` not return a list of results?

### Exercise 5: First-Successful

The primary service fails after 5 ms, while the replica succeeds after 40 ms.

1. Does `anyOf` directly satisfy the first-successful requirement?
2. How should the policy change?
3. When should exceptions be aggregated and fail?

### Exercise 6: Timeout and Losers

A primary/replica race times out after 500 ms. Primary completes after 700 ms.

1. What outcome does the caller receive at 500 ms?
2. Does primary automatically stop?
3. If primary performs a write effect, what protection is needed?

### Exercise 7: Freshness

Cache returns version 10 after 5 ms; replica returns version 12 after 25 ms.

1. Which result does `anyOf` select?
2. If the latest version is required, is first-completed suitable?
3. Propose an alternative policy.

### Exercise 8: Cancellation

The caller cancels the future returned by `anyOf`.

1. Does that guarantee both input futures are cancelled?
2. Why might `cancel(true)` not stop an HTTP request?
3. What mechanism must the adapter support?

### Reference Answers

- **Exercise 1:** `anyOf` completes around 10 ms with A's exceptional outcome. B keeps running without a separate cancellation policy.
- **Exercise 2:** The type is `CompletableFuture<Object>`. Results may be `String` or `Integer`. Use a tagged record like `CandidateResult(source, value, version)` or a sealed result hierarchy.
- **Exercise 3:** `anyOf` with no inputs returns an incomplete future. Without anyone completing it, the pipeline waits forever. Validate upfront and return a `failedFuture` with `IllegalArgumentException` or handle empty cases per business rules.
- **Exercise 4:** Use `allOf` and read each future to build the report; use `anyOf` for the first-completed cache/replica race. `allOf` is strictly a barrier returning `Void`, so callers retain individual future references.
- **Exercise 5:** No. The first exception can win `anyOf`. Use a first-success policy: record failures, wait for remaining candidates, and succeed when one normal candidate completes; fail exceptionally only when all fail.
- **Exercise 6:** The caller receives `TimeoutException`. Primary does not automatically stop because an aggregate timeout does not cancel inputs. For write effects, use stable idempotency keys, query/reconcile outcomes, and cancellation APIs if the provider supports them.
- **Exercise 7:** `anyOf` picks cache version 10 because it finished first. If the latest version is needed, wait for required sources or enforce a bounded freshness/consistency policy; collect multiple responses and pick the highest version.
- **Exercise 8:** No. Cancelling the aggregate does not propagate to inputs. `CompletableFuture` cancellation does not guarantee interrupting background work or aborting server requests. Adapters require cancellation tokens/request handles and explicit cancellation semantics; unknown outcomes still must be handled.

## Summary

`CompletableFuture.anyOf` creates a combined future that completes as soon as one input future completes first. That outcome may be a normal value, an exception, or a cancellation; the API does not await first-success, does not choose the freshest data, and does not automatically cancel losing candidates. Its return type is `CompletableFuture<Object>` because inputs may vary in type; normalize results or use tagged records to avoid blind casts. `anyOf` differs from `allOf`: one waits for a single completion, the other for all. `applyToEither` and `thenCombine` have their own composition semantics. Empty inputs must be validated upfront because `anyOf` with zero candidates returns a never-completing future. When implementing timeouts, fallbacks, or hedged requests, manage loser work, freshness, idempotency, and unknown outcomes. Choosing accurately among first-completed, first-successful, and all-completed reduces latency while preserving correctness.
