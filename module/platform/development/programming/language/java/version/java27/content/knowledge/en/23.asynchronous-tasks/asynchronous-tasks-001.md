# CompletableFuture and the Future-Completion Result Model in Java 27

When an application calls a database, an HTTP service, a storage system, or performs a long computation, the result is not always available immediately at the moment of the call. If the current thread must wait for each task to finish before starting the next independent task, response time can increase unnecessarily. Conversely, launching a large number of tasks without controlling state, errors, or resources can also overload the system.

In the **Asynchronous Tasks** chapter of **Java 27**, `CompletableFuture<T>` represents a **result of type `T` that may complete in the future**. Beyond waiting for a result, it allows declaring steps that **depend on a previous result**, combining independent tasks, handling exceptions, and specifying where subsequent work runs.

This is an official, stable API in `java.util.concurrent`, requiring no preview features. This lesson focuses on patterns that remain relevant in Java 27: `CompletionStage`, `CompletableFuture`, `Executor`, the `thenApply`/`thenCompose`/`thenCombine` methods, error handling, timeouts, cancellation, sharing results, and using virtual threads when appropriate.

Official sources: [CompletableFuture — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html), [CompletionStage — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionStage.html), [Executors — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html).

## 1. How does a deferred completion result differ from a regular value?

A synchronous method returns a value directly:

~~~~java
String loadName(String id) {
    return "Customer-" + id;
}

String name = loadName("C01");
System.out.println(name);
~~~~

With `CompletableFuture`, a method can return a **handle representing the result** before the underlying computation finishes:

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> "Customer-C01");

// Runs only after future completes normally.
CompletableFuture<Integer> nameLength =
        future.thenApply(String::length);

System.out.println(nameLength.join()); // 12
~~~~

Here, `supplyAsync` schedules the `Supplier` to run asynchronously; `thenApply` does not need to wait by blocking the thread at the declaration point. It **registers a dependent step**: once `future` has a value, that step transforms the `String` into an `Integer`.

Diagram:

~~~~text
       supplyAsync(load)
               |
       CompletableFuture<String>
               |
             thenApply
               |
       CompletableFuture<Integer>
               |
              join()
               |
      Final value or exception
~~~~

**Key distinction:** "non-blocking when registering a continuation" does not mean the entire work uses no threads or never blocks. The `Supplier` may perform blocking I/O, `join()` may wait, and some continuations may execute directly on the calling thread if the stage is already complete.

### 1.1. Three important types

| Type | Role | Capabilities |
| --- | --- | --- |
| `Future<T>` | Handle for inspecting/waiting on a future result | `get`, `cancel`, status |
| `CompletionStage<T>` | Contract for declaring processing steps once a result is available | `thenApply`, `thenCompose`, combining, recovery |
| `CompletableFuture<T>` | Implementation of both `Future` and `CompletionStage` | Registering continuations, `get/join`, actively calling `complete`/`completeExceptionally` |

`CompletionStage` **does not directly expose** methods to create a new instance, manually complete it, or wait for a result like `CompletableFuture`. When designing an API that only needs to let callers **chain processing steps**, you can return `CompletionStage<T>` instead of a `CompletableFuture<T>` that callers would have permission to complete themselves.

Do not treat `CompletionStage` as a security mechanism: an implementation might expose another API, and a caller can call `toCompletableFuture()` to interact with a compatible future. Preventing recipients from mutating state is a **contract design** decision, not a substitute for access control.

## 2. Completion states and lifecycle

A `CompletableFuture<T>` typically starts in an **incomplete** state and transitions to one of three outcomes:

~~~~text
                 Incomplete
                 /   |    \
                /    |     \
               v     v      v
        Normal(T)  Exceptional(Throwable)  Cancelled
                                              |
                                a form of exceptional completion
~~~~

- **Normal completion:** produces a value of type `T`; for reference types, this can be `null` if the API allows it.
- **Exceptional completion:** the work fails, and the future holds the exception to propagate to consumers.
- **Cancelled:** in `CompletableFuture`, `cancel(...)` is represented as a case of **exceptional completion** with `CancellationException`.

Once a future completes normally or exceptionally, it never transitions back to incomplete. Operations such as `complete`, `completeExceptionally`, and `cancel` **race** to decide the outcome for the first time; only one can succeed.

### 2.1. Creating an already-completed future

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> ready =
        CompletableFuture.completedFuture("OK");

CompletableFuture<String> failed =
        CompletableFuture.failedFuture(
                new IllegalArgumentException("Invalid code"));

System.out.println(ready.join()); // OK
// failed.join(); // CompletionException wrapping IllegalArgumentException
~~~~

`completedFuture(value)` is useful when the result is already available, for example from a cache. `failedFuture(exception)` is useful when an asynchronous API wants to report an error **as an already-failed stage** rather than throwing directly at call time.

`CompletableFuture.completedStage(value)` and `failedStage(exception)` are factories returning the restricted `CompletionStage` interface; they fit cases where you do not want to hand out direct completion control over a concrete future.

### 2.2. Manual completion

When the result source is a **callback API**, you can create an incomplete future and complete it when the callback arrives:

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> response = new CompletableFuture<>();

boolean first = response.complete("received");
boolean second = response.complete("different");

System.out.println(first);             // true
System.out.println(second);            // false
System.out.println(response.join());   // received
~~~~

Errors can be signaled with:

~~~~java
CompletableFuture<String> response = new CompletableFuture<>();
response.completeExceptionally(
        new IllegalStateException("Service unavailable"));
~~~~

A successful `complete` or `completeExceptionally` triggers the corresponding dependent stages. When multiple callbacks race (success, timeout, error, cancellation), clearly define which path can complete first and ensure others are ignored once the future is already complete.

**Never create a `new CompletableFuture<>()` and forget to call `complete` or `completeExceptionally`.** That future can remain incomplete forever, causing `join()` or dependent steps to never finish.

## 3. Starting asynchronous tasks: `supplyAsync` and `runAsync`

### 3.1. Distinguishing value-returning and void tasks

| API | Input | Result |
| --- | --- | --- |
| `supplyAsync(Supplier<U>)` | Function that computes and returns `U` | `CompletableFuture<U>` |
| `runAsync(Runnable)` | Work that returns no value | `CompletableFuture<Void>` |
| `supplyAsync(Supplier<U>, Executor)` | Function and caller-chosen execution target | `CompletableFuture<U>` |
| `runAsync(Runnable, Executor)` | Work and caller-chosen execution target | `CompletableFuture<Void>` |

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> count =
        CompletableFuture.supplyAsync(() -> 3 + 4);

CompletableFuture<Void> notification =
        CompletableFuture.runAsync(() -> System.out.println("Started"));

System.out.println(count.join()); // 7
notification.join();              // Wait for work to finish
~~~~

`runAsync` is appropriate when there is no business value to return, such as emitting a notification **in a context that already has suitable retry/reliability handling**. Do not treat `CompletableFuture<Void>` as proof of durable persistence to a queue or external service unless the system actually guarantees that.

### 3.2. Where does it run without an explicit Executor?

For a standard `CompletableFuture`, async methods **without an Executor** typically use `ForkJoinPool.commonPool()` when the common pool has a parallelism greater than 1; otherwise, the JDK uses an executor that creates a new thread per async task. Subclasses of `CompletableFuture` can override `defaultExecutor()` for non-static async methods.

Do not assume:

- Every `supplyAsync` call creates a **virtual thread**.
- The call runs on the HTTP thread handling the request.
- The common pool is suitable for all blocking I/O.
- Thousands of unbounded tasks will cause no resource issues.

If an application needs concurrency limits, thread naming, metrics tracking, or CPU/I/O workload isolation, **pass an Executor whose lifecycle is managed by the application**.

### 3.3. Example using a managed Executor

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExplicitExecutorDemo {
    static int calculate(int input) {
        return Math.multiplyExact(input, 2);
    }

    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
            CompletableFuture<Integer> first =
                    CompletableFuture.supplyAsync(
                            () -> calculate(10), executor);

            CompletableFuture<Integer> second =
                    CompletableFuture.supplyAsync(
                            () -> calculate(15), executor);

            System.out.println(first.thenCombine(
                    second, Integer::sum).join()); // 50
        }
    }
}
~~~~

In Java 27, `ExecutorService` implements `AutoCloseable`, so it can be used with `try-with-resources`. Closing an executor per the `close()` contract can wait for submitted tasks to finish; **do not** create a local executor and close it immediately if the method needs to return a future awaiting continuations that may still be scheduled on that executor.

`newFixedThreadPool` uses an unbounded queue by factory contract, so **limiting worker count does not limit the number of queued tasks**. High-load applications may need a `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy.

## 4. From a single result to a pipeline: `thenApply`, `thenAccept`, `thenRun`

The three common methods have distinct semantics:

| Method | Receives previous result? | Returns new result? | New stage type |
| --- | --- | --- | --- |
| `thenApply(Function<T,U>)` | Yes | Yes, `U` | `CompletionStage<U>` |
| `thenAccept(Consumer<T>)` | Yes | No | `CompletionStage<Void>` |
| `thenRun(Runnable)` | Does not receive previous value | No | `CompletionStage<Void>` |

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> name =
        CompletableFuture.completedFuture("  Alice  ");

CompletableFuture<String> normalized =
        name.thenApply(String::strip)
            .thenApply(String::toUpperCase);

CompletableFuture<Void> printed =
        normalized.thenAccept(System.out::println);

CompletableFuture<Void> after =
        printed.thenRun(() -> System.out.println("Done"));

after.join();
// ALICE
// Done
~~~~

Each `then...` creates a new stage representing the next processing result. If the previous stage completes exceptionally, `thenApply`/`thenAccept`/`thenRun` steps that require a normal result normally **do not run**; the dependent future completes exceptionally as well unless a recovery step is attached.

### 4.1. Do methods without `Async` run on a different thread?

**There is no such guarantee.** By the `CompletableFuture` contract, continuations of methods without the `Async` suffix may run on the thread that completed the previous future **or another thread invoking the completion operation**. If the stage is already complete at registration time, the callback may execute immediately on the registering thread.

~~~~java
CompletableFuture<String> ready =
        CompletableFuture.completedFuture("ready");

CompletableFuture<String> mapped =
        ready.thenApply(text -> text + "!");

System.out.println(mapped.join()); // ready!
~~~~

The example above does not prove an extra thread is involved. If the callback blocks for a long time, it can stall the thread that completed the source or the thread registering the stage.

### 4.2. What is `thenApplyAsync`?

`thenApplyAsync` requests that the transformation step execute using the stage's **asynchronous execution mode**, with either the default executor or a specified executor:

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    CompletableFuture<String> result =
            CompletableFuture.completedFuture("input")
                    .thenApplyAsync(String::toUpperCase, executor);

    System.out.println(result.join()); // INPUT
}
~~~~

Corresponding methods include `thenAcceptAsync`, `thenRunAsync`, and overloads accepting an `Executor`. The `Async` suffix **is not a promise of a new thread per call**; behavior depends on the executor. If you pass a direct executor that runs on the caller thread, execution may not be concurrent.

## 5. `thenCompose`: chaining dependent asynchronous tasks

Suppose you need to fetch an account ID and then use that ID to query its status. The second step **depends on the result** of the first step and itself returns a future.

If you use `thenApply`:

~~~~java
CompletableFuture<CompletableFuture<String>> nested =
        loadAccountIdAsync()
                .thenApply(id -> loadStatusAsync(id));
~~~~

The result becomes `CompletableFuture<CompletableFuture<String>>`: a future containing another future. This is rarely what the caller wants.

Use `thenCompose` instead:

~~~~java
CompletableFuture<String> status =
        loadAccountIdAsync()
                .thenCompose(id -> loadStatusAsync(id));
~~~~

`thenCompose` **flattens** the two sequential steps: when the first stage produces the ID, it invokes the function to create the second stage, and the new stage depends on the result of that second stage. This is the asynchronous equivalent of `flatMap` on a value container.

Below is a **complete** program, saved as `ComposeDemo.java`:

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public class ComposeDemo {
    static CompletionStage<String> loadAccountIdAsync() {
        return CompletableFuture.completedStage("A-100");
    }

    static CompletionStage<String> loadStatusAsync(String id) {
        return CompletableFuture.completedStage("active:" + id);
    }

    static CompletionStage<String> loadAccountStatusAsync() {
        return loadAccountIdAsync()
                .thenCompose(ComposeDemo::loadStatusAsync);
    }

    public static void main(String[] args) {
        System.out.println(
                loadAccountStatusAsync().toCompletableFuture().join());
        // active:A-100
    }
}
~~~~

**Note:** the stages in this example are already completed to illustrate return types. `thenCompose` does not create extra threads on its own or turn a synchronous call into an asynchronous one. In real applications, `loadAccountIdAsync` and `loadStatusAsync` typically obtain results from async I/O or work scheduled via an executor.

### 5.1. `thenApply` vs. `thenCompose`

| Function in next step | Correct method | Result type |
| --- | --- | --- |
| `String -> Integer` | `thenApply` | `CompletionStage<Integer>` |
| `String -> CompletionStage<Integer>` | `thenCompose` | `CompletionStage<Integer>` |
| `String -> void` | `thenAccept` | `CompletionStage<Void>` |
| `() -> void`, no previous input needed | `thenRun` | `CompletionStage<Void>` |

Do not call `join()` inside `thenApply` to "flatten" a future when `thenCompose` can be used: doing so risks unnecessary blocking and can cause deadlock or starvation on small executors.

## 6. Combining two independent tasks: `thenCombine`

If two tasks **do not depend on each other**, start them independently and combine their results once both complete. There is no need to wait for task A to finish before starting task B.

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> customer =
        CompletableFuture.supplyAsync(() -> "Lan");

CompletableFuture<Integer> availableItems =
        CompletableFuture.supplyAsync(() -> 8);

CompletableFuture<String> summary =
        customer.thenCombine(
                availableItems,
                (name, count) -> name + " has " + count + " items");

System.out.println(summary.join()); // Lan has 8 items
~~~~

`thenCombine` takes the results of both stages and invokes `BiFunction<T,U,V>` once **both complete normally**. This is a **fan-in** combination. Independent tasks may progress concurrently, though actual timing and parallelism depend on the executor and system state.

### 6.1. Dependency diagram

~~~~text
        loadCustomerAsync()       loadInventoryAsync()
                 \                  /
                  \                /
                   thenCombine(...)
                         |
                  buildSummary
                         |
                 CompletableFuture<Summary>
~~~~

**Common mistake:** writing:

~~~~java
CompletableFuture<String> sequential =
        loadCustomerAsync()
                .thenCompose(customer ->
                        loadInventoryAsync()
                                .thenApply(inventory ->
                                        customer + inventory));
~~~~

In the expression above, `loadInventoryAsync()` is only invoked after `customer` completes, so the two tasks **are no longer started independently**. If there is no data dependency, launch both first and use `thenCombine`.

### 6.2. Other combining methods

| API | Purpose |
| --- | --- |
| `thenCombine(other, fn)` | Wait for two results and produce a new value |
| `thenAcceptBoth(other, action)` | Wait for two results and perform an action, returning a `Void` stage |
| `runAfterBoth(other, action)` | Wait for both without needing to read their values |
| `applyToEither(other, fn)` | When **either completes normally**, use its value to compute a result |
| `acceptEither(other, action)` | When either completes normally, run a `Consumer` |
| `runAfterEither(other, action)` | Run a `Runnable` when either stage completes normally |

The `either` family should not be viewed as a mechanism that "races two tasks and automatically cancels the loser." Cancelling or stopping side effects of the remaining branch must be designed separately.

If one branch fails while the other succeeds, the contract of `either` stages does not guarantee that the result will always pick the succeeding branch in every race; read the `CompletionStage` exception rules carefully. If you require the **first successful result** with an explicit failure policy, design a clear algorithm and completion rule instead of inferring it from method names.

## 7. Waiting on multiple futures: `allOf` and `anyOf`

### 7.1. `allOf`: all completed

`CompletableFuture.allOf(...)` creates a `CompletableFuture<Void>` that completes when **all input futures complete**. It does not automatically combine output values into a `List<T>`.

~~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AllOfDemo {
    public static void main(String[] args) {
        CompletableFuture<String> a =
                CompletableFuture.supplyAsync(() -> "A");
        CompletableFuture<String> b =
                CompletableFuture.supplyAsync(() -> "B");
        CompletableFuture<String> c =
                CompletableFuture.supplyAsync(() -> "C");

        CompletableFuture<List<String>> combined =
                CompletableFuture.allOf(a, b, c)
                        .thenApply(ignored ->
                                List.of(a.join(), b.join(), c.join()));

        System.out.println(combined.join()); // [A, B, C]
    }
}
~~~~

Because `thenApply` only runs when `allOf` completes normally, calling `join()` on the succeeded futures will not wait further in this case. **The order of the output list is defined by the code** (`a`, `b`, `c`), regardless of task completion order.

If one or more inputs complete exceptionally, the `allOf` result completes exceptionally; if multiple fail, **there is no guarantee which error is reported first**. `allOf` is not a collector that gathers every failure cause; if you need the full list of errors, map each task's result into a status representation and collect according to your policy.

### 7.2. `allOf` with a dynamic list

~~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;

static CompletableFuture<List<String>> combine(
        List<CompletableFuture<String>> futures) {

    CompletableFuture<?>[] array =
            futures.toArray(new CompletableFuture<?>[0]);

    return CompletableFuture.allOf(array)
            .thenApply(ignored -> futures.stream()
                    .map(CompletableFuture::join)
                    .toList());
}
~~~~

This snippet assumes the `futures` list contains no `null` elements and **is not mutated during processing**. In a real API, you can snapshot the structure with `List.copyOf(futures)` to prevent element count changes after creating the array. This is a **method example to place inside a class**, not a standalone program.

For an empty input, `allOf()` **completes normally immediately**, and the `combine` snippet above returns an empty list.

### 7.3. `anyOf`: first completed result, including errors

`CompletableFuture.anyOf(a, b, ...)` creates a `CompletableFuture<Object>` that receives the result or exception of **whichever future completes first**.

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> first =
        CompletableFuture.completedFuture("cached");

CompletableFuture<String> second =
        CompletableFuture.supplyAsync(() -> "remote");

Object winner = CompletableFuture.anyOf(first, second).join();
System.out.println(winner); // cached
~~~~

In this example, `first` is already complete before calling `anyOf`. With two truly running tasks, **which branch wins is unpredictable**.

Comparison:

| Property | `allOf` | `anyOf` |
| --- | --- | --- |
| Completion condition | All inputs complete | One input completes |
| Return type | `CompletableFuture<Void>` | `CompletableFuture<Object>` |
| Reading individual inputs | Must read each future separately | Receives the value of the winning future |
| On error | Result may complete exceptionally | An error can be the first outcome |
| Stops remaining tasks? | No | No |
| Empty list | Completes immediately | Result **never completes** |

Specifically, `anyOf()` **with no inputs** returns an incomplete future. Do not call `join()` on it unless the system has a way to complete it, as it can wait indefinitely. If an API allows empty lists, handle the empty case at the business boundary.

## 8. Errors are an outcome branch: `exceptionally`, `handle`, `whenComplete`

In an asynchronous system, an exception does not necessarily appear when **creating** the future. It can occur on a worker thread, complete the future exceptionally, and propagate through dependent stages.

### 8.1. `exceptionally`: provide a fallback value on error

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> result =
        CompletableFuture.<String>failedFuture(
                new IllegalStateException("Backend unavailable"))
        .exceptionally(error -> "temporary-unavailable");

System.out.println(result.join()); // temporary-unavailable
~~~~

`exceptionally` only runs when the previous stage completes exceptionally, producing a **replacement value of the same type `T`**. If the previous stage succeeds, the callback does not run and the normal value is preserved.

Do not return a "fake success" value if downstream cannot distinguish a failure. For example, in a payment service, replacing an exception with `"PAID"` misleads the system about actual state. Choose a fallback with clear semantics, or use a result type that distinguishes success from failure.

### 8.2. `handle`: inspect both success and failure and produce a new value

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> status =
        CompletableFuture.supplyAsync(() -> 100 / 2)
                .handle((value, error) ->
                        error == null
                                ? "OK:" + value
                                : "FAILED:" + error.getClass().getSimpleName());

System.out.println(status.join()); // OK:50
~~~~

`handle(BiFunction<T,Throwable,U>)` is **always** called when the previous stage completes, with `error == null` on the success path or `error != null` on the failure path. `value` can be `null` even on success if `null` is a valid result; therefore **never use `value == null` to detect an error**.

`handle` can change the result type. In the example, `T=Integer` and `U=String`.

### 8.3. `whenComplete`: observe without changing the result

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> value =
        CompletableFuture.completedFuture(42)
                .whenComplete((result, error) -> {
                    if (error == null) {
                        System.out.println("Completed: " + result);
                    } else {
                        System.out.println("Failed");
                    }
                });

System.out.println(value.join()); // 42
~~~~

`whenComplete` is suited for **recording metrics or observation**. It preserves the source stage's result or exception when the callback finishes normally. If the callback itself throws an exception when the source succeeded, the dependent stage fails with the callback's exception. If the source already failed and the callback also throws, the source's error takes precedence per contract.

**Do not use `whenComplete` for recovery by trying to `return` a value:** its callback is a `BiConsumer`, not a value-producing function. Use `exceptionally` or `handle` when you want to alter the result.

### 8.4. Quick comparison

| API | When does callback run? | Produces a new result? | Purpose |
| --- | --- | --- | --- |
| `thenApply(fn)` | Success | Yes | Transform result |
| `exceptionally(fn)` | Failure | Yes, same type | Synchronous recovery |
| `handle(fn)` | Success **or** failure | Yes, can change type | Branch on outcome |
| `whenComplete(action)` | Success **or** failure | Not intended to change value | Logging/metrics/lightweight cleanup |
| `exceptionallyCompose(fn)` | Failure | Uses **CompletionStage<T>** produced by fn | Asynchronous recovery |

### 8.5. `exceptionallyCompose`: when the fallback is also an async task

A recovery path may need to call a backup service, meaning it returns **another stage**:

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

static CompletionStage<String> primaryAsync() {
    return CompletableFuture.failedFuture(
            new IllegalStateException("Primary failed"));
}

static CompletionStage<String> fallbackAsync() {
    return CompletableFuture.completedStage("secondary-response");
}

static CompletionStage<String> loadWithFallback() {
    return primaryAsync()
            .exceptionallyCompose(error -> fallbackAsync());
}
~~~~

`exceptionallyCompose` is cleaner than `exceptionally` when the fallback **itself returns a future**. The snippet above shows illustrative methods to place in a class; in real systems, do not retry blindly forever. Establish clear policies for which errors are retryable, retry counts, timeouts, and operation idempotency.

### 8.6. Avoid overly broad error handling

A pipeline can fail due to business errors, invalid data, timeouts, cancellation, or programming bugs. Do not collapse every `Throwable` into a single default value indiscriminately:

~~~~java
// Anti-pattern if this API must report payment errors accurately:
future.exceptionally(error -> new PaymentResult("SUCCESS"));
~~~~

For systems needing consistent reporting, you can use a sealed interface/record outcome:

~~~~java
sealed interface LookupOutcome permits Found, Unavailable {
}

record Found(String value) implements LookupOutcome {
}

record Unavailable(String reason) implements LookupOutcome {
}
~~~~

`CompletableFuture<LookupOutcome>` then expresses **business** outcomes, while exceptional completion represents computation/infrastructure failures or states where no normal result can be provided. How errors map to outcomes should be documented in the API contract.

## 9. Retrieving results: `join()`, `get()`, `getNow()`

Result-retrieval methods have different blocking and exception policies. Choose them according to the program's **synchronization boundary**.

| API | Can wait? | Primary exception on failure | Notes |
| --- | --- | --- | --- |
| `join()` | Yes | `CompletionException` (unchecked), or `CancellationException` | Convenient at pipeline boundaries |
| `get()` | Yes | `ExecutionException`, `InterruptedException` (checked), or `CancellationException` | Follows the `Future` contract |
| `get(timeout, unit)` | Yes, up to wait duration | Adds `TimeoutException` (checked) | Caller **wait** timeout |
| `getNow(valueIfAbsent)` | No | `CompletionException`/`CancellationException` if already failed | Returns fallback when incomplete; does not complete the future |
| `isDone()` | No | No | Only reports whether completed (by any means) |
| `isCompletedExceptionally()` | No | No | Checks whether completed abnormally |
| `isCancelled()` | No | No | Checks cancelled status per future state |

### 9.1. `join` vs. `get`

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

CompletableFuture<String> failed =
        CompletableFuture.failedFuture(
                new IllegalArgumentException("Invalid ID"));

try {
    failed.join();
} catch (CompletionException exception) {
    System.out.println(exception.getCause().getMessage());
    // Invalid ID
}

try {
    failed.get();
} catch (ExecutionException exception) {
    System.out.println(exception.getCause().getMessage());
    // Invalid ID
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
}
~~~~

`get()` is an interruptible API under the `Future` contract, so callers must handle `InterruptedException`. With `join()`, callers do not have to declare checked exceptions; when work fails, they typically receive a `CompletionException` wrapping the original cause, aside from cases like cancellation.

For APIs running on threads with an interruption policy, do not replace all `get()` calls with `join()` just to avoid checked exceptions. Consider where waiting is allowed and how cancellation signals should be respected.

### 9.2. `getNow` does not trigger computation

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> pending = new CompletableFuture<>();

System.out.println(pending.getNow("not-ready")); // not-ready
System.out.println(pending.isDone());             // false

pending.complete("ready");
System.out.println(pending.getNow("not-ready")); // ready
~~~~

`getNow` does not wait and **does not alter the future's state**. If the stage completed abnormally, it still throws the corresponding exception rather than returning the fallback value. Because a valid result can be `null`, do not infer that a future is incomplete merely by checking `getNow(null) == null`.

### 9.3. Place blocking points at clear boundaries

In a service returning `CompletionStage<T>`, let the client decide when to wait or register callbacks:

~~~~java
CompletionStage<String> stage = loadStatusAsync();

// Does not block at creation time:
CompletionStage<String> upper = stage.thenApply(String::toUpperCase);

// Call join only if this is truly a boundary requiring a synchronous result:
String result = upper.toCompletableFuture().join();
~~~~

Do not insert `join()` between pipeline steps just to read intermediate values when `thenApply`, `thenCompose`, or `thenCombine` can be used. Blocking calls on a small-worker executor can cause **thread starvation** or even deadlock for tasks needed to complete the future.

## 10. Timeouts: limiting wait time does not stop the task

A remote call may hang or respond too late. `CompletableFuture` provides timeout methods, but you must distinguish **future state** from **running work**.

### 10.1. `orTimeout`: complete exceptionally on deadline

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> stage =
        CompletableFuture.supplyAsync(() -> "OK");

stage.orTimeout(2, TimeUnit.SECONDS);
System.out.println(stage.join()); // OK if completed within 2 seconds
~~~~

If the stage is not complete within the deadline, `orTimeout` completes it **exceptionally with `TimeoutException`**. It returns **the same future (`this`)**, not an independent stage.

Therefore:

~~~~java
CompletableFuture<String> raw = new CompletableFuture<>();
CompletableFuture<String> limited =
        raw.orTimeout(1, TimeUnit.SECONDS);

System.out.println(raw == limited); // true
~~~~

This is especially important if `raw` is shared among multiple clients: attaching `orTimeout` directly to it can mutate the **shared state** and affect all dependent clients.

### 10.2. `completeOnTimeout`: return a fallback value

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> cachedValue = new CompletableFuture<>();

cachedValue.completeOnTimeout(
        "temporarily-unavailable",
        100, TimeUnit.MILLISECONDS);

System.out.println(cachedValue.join());
// temporarily-unavailable if nothing completes it before the deadline
~~~~

`completeOnTimeout(value, timeout, unit)` completes the future normally with the **provided value** upon expiration; it also **returns the same future**. A service can use this approach if the fallback value is a **permissible business outcome**.

Do not use fallbacks like "paid" or "persisted" when the actual work has not finished. Distinguish **genuine success results** from **fallback data**; consider dedicated result types such as `CacheHit` or `Unavailable`.

### 10.3. Wait timeout: `get(timeout, unit)`

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.ExecutionException;

CompletableFuture<String> pending = new CompletableFuture<>();

try {
    pending.get(50, TimeUnit.MILLISECONDS);
} catch (TimeoutException exception) {
    System.out.println("Caller stopped waiting");
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
} catch (ExecutionException exception) {
    System.out.println("Task failed");
}

System.out.println(pending.isDone()); // false
~~~~

`get(timeout, unit)` **only limits how long the `get` call waits**. When it throws `TimeoutException`, the source future may still be incomplete and actively processed by the producer.

Comparison:

| API | On expiration | Is the source future mutated? |
| --- | --- | --- |
| `get(timeout, unit)` | Caller receives `TimeoutException` | **No**, not by waiting timing out |
| `orTimeout(timeout, unit)` | Future completes **exceptionally** | **Yes**, directly on the target future |
| `completeOnTimeout(value, timeout, unit)` | Future completes **normally** with fallback | **Yes**, directly on the target future |

### 10.4. Timeouts do not automatically interrupt background work

`orTimeout`, `completeOnTimeout`, and `get(timeout)` offer no promise that an ongoing computation, database query, or HTTP request has stopped. The task may continue holding resources or producing side effects even after the caller receives a timeout.

Therefore:

- Configure **connect/read/request timeouts** directly on the I/O library or client.
- Use the client's or task's dedicated **cancellation** mechanism if supported.
- Bound the number of in-flight tasks or concurrent requests.
- Design external writes to be **idempotent** when retries are possible.
- Never let completing a future on timeout replace closing resources or stopping unnecessary work.

If you want to limit the wait time for **one caller branch** without mutating the source future's state, consider creating a **separate dependent stage** and applying the timeout to that branch, or using `get(timeout)` at the wait point:

~~~~java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> view = source.copy();

view.orTimeout(1, TimeUnit.SECONDS);
// Timeout mutates view; does not directly complete source.
~~~~

`copy()` returns a dependent future reflecting the source's result, without creating a new computation. Once `view` times out, `source` completing later does not revert `view` back to success. And **the source task may still keep running**.

## 11. Cancellation: cancelling a future differs from cancelling work

`CompletableFuture.cancel(boolean mayInterruptIfRunning)` attempts to complete the future with `CancellationException` if it is not yet complete. The `CompletableFuture` contract specifies that the `mayInterruptIfRunning` argument **has no practical effect** here: the future does not directly control the background computation, so cancelling **does not use interruption to guarantee stopping the computation**.

~~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> pending = new CompletableFuture<>();

boolean cancelled = pending.cancel(true);
System.out.println(cancelled);         // true
System.out.println(pending.isCancelled()); // true

try {
    pending.join();
} catch (CancellationException exception) {
    System.out.println("Cancelled");
}
~~~~

Incomplete dependent futures may complete exceptionally with a `CompletionException` whose cause is `CancellationException`. Cancellation does not automatically propagate as an interruption signal across the entire source–dependent chain.

### 11.1. Cooperative cancellation

For tasks you control, the system can pass a cancellation token or request the task to stop via the specific executor/client mechanism. For example, code running on a thread can check `Thread.currentThread().isInterrupted()` or honor `InterruptedException` from blocking APIs.

~~~~java
static String performInterruptibleWork() {
    try {
        Thread.sleep(200);
        return "done";
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Work interrupted", exception);
    }
}
~~~~

This is an example of **a task cooperating with interruption**, not a demonstration that `CompletableFuture.cancel(true)` will interrupt a thread running `supplyAsync`. When true cancellation is needed, design an explicit bridge between caller cancellation and the task owned by the executor or client.

### 11.2. Do not confuse "stopped waiting" with "rolled back"

A money transfer request may already have been sent to a server before the caller times out. If no response is received, the real state may be "unknown," not necessarily "failed" or "cancelled."

Systems with side effects need mechanisms to determine true state, such as idempotency keys, status queries, transaction IDs, or dedicated workflows. `CompletableFuture` only reflects the result of an in-JVM computation promise, not distributed transaction semantics.

## 12. Executors, virtual threads, and choosing an execution model in Java 27

`CompletableFuture` describes **result dependencies**. `Executor` describes **where work is scheduled to run**. The two concepts should not be conflated.

| Scenario | Suitable option to consider | What must be controlled |
| --- | --- | --- |
| Independent CPU-bound computation | Pool with worker count sized to CPU | Parallelism and CPU load |
| High-volume blocking I/O | `Executors.newVirtualThreadPerTaskExecutor()` | Concurrent requests to services, timeouts, resources |
| Very fast transformation after completion | `thenApply` | Callback may run on the thread completing the stage |
| Continuation that may block or needs isolation from completion thread | `thenApplyAsync(..., executor)` | Executor must stay alive and have a suitable load policy |
| Truly async connection from a client library | `CompletionStage` created by the client | Avoid wrapping unnecessarily in `supplyAsync` |
| Child work tightly scoped to a request lifecycle | Explicit lifecycle design, cancellation, and cleanup | Avoid leaving tasks running after the request ends |

### 12.1. Virtual threads are a stable feature

Virtual threads became official in Java 21 and are present in Java 27. You can create an executor that spawns **one virtual thread per task**:

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VirtualThreadFutureDemo {
    public static void main(String[] args) {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            CompletableFuture<String> a =
                    CompletableFuture.supplyAsync(
                            () -> "first:" + Thread.currentThread().isVirtual(),
                            executor);

            CompletableFuture<String> b =
                    CompletableFuture.supplyAsync(
                            () -> "second:" + Thread.currentThread().isVirtual(),
                            executor);

            System.out.println(a.thenCombine(b,
                    (left, right) -> left + ", " + right).join());
            // first:true, second:true
        }
    }
}
~~~~

No preview flags are needed for `Executors.newVirtualThreadPerTaskExecutor()`. Unlike a fixed thread pool, this executor can create **very many virtual threads**; the number of tasks hitting a database or HTTP service still needs to be bounded.

Virtual threads help sequential-style blocking code scale better for many I/O workloads, but they do not make CPU-heavy work use less CPU, do not make external service calls faster, and do not automatically turn every I/O API into nonblocking I/O.

### 12.2. Limit concurrency even with virtual threads

For example, if a system allows at most five tasks to call an external service concurrently:

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

static <T> CompletableFuture<T> limitedAsync(
        Supplier<T> operation,
        Executor executor,
        Semaphore permits) {

    return CompletableFuture.supplyAsync(() -> {
        try {
            permits.acquire();
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new CompletionException(exception);
        }

        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }, executor);
}
~~~~

This is an illustrative method placed in a class. `permits` must be **a shared `Semaphore` across calls sharing the same limit**, e.g., `new Semaphore(5)`. Thus, at most five `operation.get()` calls can execute concurrently through this adapter.

**Important limitation:** the `Semaphore` here limits **the number of tasks currently inside the call region**, not the total number of futures/tasks created or waiting for a permit. Under extreme load, the application still needs **admission control on incoming requests**, bounded queues, rate limiting, or system-level backpressure.

### 12.3. Do not mix `CompletionStage` with preview structured concurrency

Java SE 27 also has `StructuredTaskScope` in **preview status**, meaning it is only available when preview features are enabled and the API may continue to evolve. Because this lesson requires **using only stable, current APIs without relying on preview features**, the examples **do not use `StructuredTaskScope`**.

This does not make `CompletableFuture` obsolete: it remains the official API for deferred completion results and stage coordination. When designing a parent task that must control the full lifecycle of child tasks, evaluate tools and target JDK version requirements separately rather than assuming `CompletableFuture` automatically provides scope-based lifecycle structure.

## 13. Designing safe asynchronous APIs

### 13.1. Return `CompletionStage<T>` instead of exposing `complete` when unnecessary

An interface can publish a **continuation contract** without letting callers directly mutate completion state:

~~~~java
import java.util.concurrent.CompletionStage;

interface AccountService {
    CompletionStage<AccountView> loadAccount(String accountId);
}

record AccountView(String accountId, String ownerName) {
}
~~~~

This makes clear that callers can register `thenApply`, `handle`, or convert via `toCompletableFuture()` when needed, while the implementation retains control over execution. However, merely changing the **static type** is not a mechanism that locks down all intervention.

### 13.2. `minimalCompletionStage` and `copy`

If you already hold an internal `CompletableFuture<T>`:

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

CompletableFuture<String> internal = new CompletableFuture<>();

CompletionStage<String> publicStage =
        internal.minimalCompletionStage();

CompletableFuture<String> dependentCopy =
        internal.copy();
~~~~

| Method | Intent | Consequence |
| --- | --- | --- |
| `minimalCompletionStage()` | Expose a minimal `CompletionStage` surface | `CompletableFuture` operations outside the interface are unsupported on the minimal object |
| `copy()` | Create a dependent future mirroring the final outcome, preventing callers from directly `complete`-ing the **source future** | Callers can complete/cancel the **copy**, not the source |
| Returning `CompletionStage<T>` only in the signature | Restrict visible API at compile time | Does not by itself prevent underlying implementation access |

`copy()` does not create a **deep copy of the `T` value**. If `T` is a mutable `List`, recipients can still mutate elements through aliases unless the application performs defensive copying.

**Note:** `CompletionStage.toCompletableFuture()` is part of the contract. When designing boundaries across different trust domains, enforce permissions at the business/data layer rather than treating "returning only `CompletionStage`" as a sandbox.

### 13.3. Result values can be null

`CompletableFuture.completedFuture(null)` is valid. For ordinary stages, `null` can be a normal completion value; therefore:

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> absent =
        CompletableFuture.completedFuture(null);

System.out.println(absent.isCompletedExceptionally()); // false
System.out.println(absent.join() == null);             // true
~~~~

Do not infer "`null` means exception" or "incomplete." If the domain needs to distinguish **not found**, **valid but empty**, and **error**, use `Optional<T>` or a domain result type with explicit meaning, and reserve exceptional completion for defined failures.

### 13.4. Data sharing and memory visibility

Per the `CompletionStage` contract, actions before submitting a computation *happen-before* that computation, and actions of a stage happen-before actions of dependent stages after that stage completes.

However, this **does not make all shared objects thread-safe**. If a stage returns a mutable `ArrayList` and multiple continuations mutate it concurrently, a data race can still occur.

~~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

CompletableFuture<List<String>> names =
        CompletableFuture.supplyAsync(() -> {
            List<String> result = new ArrayList<>();
            result.add("An");
            result.add("Binh");
            return List.copyOf(result);
        });

// Two continuations only read an unmodifiable snapshot.
CompletableFuture<Integer> count = names.thenApply(List::size);
CompletableFuture<String> first = names.thenApply(List::getFirst);
~~~~

In this example, `List.copyOf` protects the **list structure** from subsequent additions, removals, or replacements; the elements are immutable `String` instances, making them safe to share. If elements are mutable objects, additional policies around aliasing and defensive copying are required.

### 13.5. Context and `ThreadLocal`

Because continuations can run on different threads and `*Async` can switch to another executor, **do not assume a `ThreadLocal` set on the future-creating thread will automatically appear in every callback**. Furthermore, worker thread reuse can leak stale request data if context is not cleared properly.

For data like correlation ID, tenant ID, or user ID, pass it **explicitly** via parameters or an immutable context object, or use a chosen and tested context propagation mechanism. Do not rely on incidental thread scheduling to preserve authorization context.

## 14. Comprehensive example: building a dashboard view from two services

Suppose an admin page needs to display:

- Customer profile: `Profile`.
- Product inventory: `Availability`.
- Combined result: `Dashboard`.

The two sources are independent, so start them concurrently; then combine their results, apply a timeout to the **caller-side result**, and block only at the console application boundary.

The following is a complete program that can be saved as `DashboardAsyncDemo.java`:

~~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

record Profile(String customerId, String displayName) {
}

record Availability(String sku, int remaining) {
}

record Dashboard(Profile profile, Availability availability) {
}

public class DashboardAsyncDemo {
    private static void simulateBlockingIo() {
        try {
            Thread.sleep(30);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new CompletionException(exception);
        }
    }

    private static Profile fetchProfile(String customerId) {
        simulateBlockingIo();
        return new Profile(customerId, "Nguyen An");
    }

    private static Availability fetchAvailability(String sku) {
        simulateBlockingIo();
        return new Availability(sku, 12);
    }

    static CompletionStage<Dashboard> loadDashboard(
            String customerId,
            String sku,
            Executor executor) {

        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(executor, "executor");

        if (customerId.isBlank() || sku.isBlank()) {
            return CompletableFuture.failedStage(
                    new IllegalArgumentException("IDs must not be blank"));
        }

        CompletableFuture<Profile> profile =
                CompletableFuture.supplyAsync(
                        () -> fetchProfile(customerId), executor);

        CompletableFuture<Availability> availability =
                CompletableFuture.supplyAsync(
                        () -> fetchAvailability(sku), executor);

        return profile.thenCombine(availability, Dashboard::new);
    }

    public static void main(String[] args) {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            // Only this client's instance has a 2-second limit.
            CompletableFuture<Dashboard> result =
                    loadDashboard("C01", "BOOK-01", executor)
                            .toCompletableFuture()
                            .orTimeout(2, TimeUnit.SECONDS);

            Dashboard dashboard = result.join();
            System.out.println(dashboard.profile().displayName());
            // Nguyen An
            System.out.println(dashboard.availability().remaining());
            // 12
        }
    }
}
~~~~

### 14.1. Analyzing the execution flow

~~~~text
main()
   |
   +--> virtual-thread executor
   |
   +--> loadDashboard(C01, BOOK-01)
         |                    |
         v                    v
    fetchProfile         fetchAvailability
         |                    |
         +-----thenCombine----+
                    |
                    v
               Dashboard
                    |
                orTimeout
                    |
                  join()
                    |
                 Display
~~~~

1. Inputs are checked for `null` and blank values. Blank inputs return an **exceptionally** completed stage, consistent with an asynchronous contract.
2. Both suppliers are submitted to the executor **before** `thenCombine`; they do not depend on each other's results.
3. `thenCombine` constructs `Dashboard` only when both complete normally.
4. The result is bounded to 2 seconds with `orTimeout`. In this program, the future is **not shared with other callers**, so having timeout mutate the result future is intentional.
5. `join` appears only at the `main` boundary, where the console application needs values to print.
6. `try-with-resources` manages the executor lifecycle; upon exiting the block, the executor closes per contract.

If either supplier fails, `result` may complete exceptionally and `join` throws `CompletionException`. In production applications, the calling layer needs a policy to map errors into HTTP responses, UI messages, or business result types. The example does not pretend that a real backend will always respond in 30 ms.

### 14.2. What if you want a fallback?

For example, a statistics page that allows displaying inventory quantity as "unknown":

~~~~java
record StockDisplay(String sku, Integer available) {
    // available == null means no data yet; document clearly
    // or use a dedicated result type instead of null in real APIs.
}

CompletableFuture<StockDisplay> stockDisplay =
        CompletableFuture.supplyAsync(
                () -> new StockDisplay("BOOK-01", 12), executor)
        .exceptionally(error ->
                new StockDisplay("BOOK-01", null));
~~~~

This is an illustrative snippet placed **inside a method with a managed `executor` variable**. Such a fallback is appropriate only when "unknown" is an acceptable state. Do not use it to decide **whether an order may be placed** if the system requires reliable stock data.

## 15. Testing asynchronous code by state, not by sleeping

Tests that rely on `Thread.sleep(100)` and assume a future should be done are prone to flakiness on slow machines or busy CI runners. Use futures that the test **explicitly completes** to verify exact conditions.

### 15.1. Testing `thenApply` and `thenCompose` without real threads

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> source = new CompletableFuture<>();
CompletableFuture<Integer> transformed =
        source.thenApply(value -> value * 2);

System.out.println(transformed.isDone()); // false

source.complete(21);

System.out.println(transformed.join()); // 42
~~~~

Benefits:

- Independent of schedulers.
- No need to create an executor just to test logic.
- Verifies state both before and after source completion.

Similarly, for `thenCompose`, you can use two separate incomplete futures to verify that the resulting stage **completes only after both required milestones**:

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> first = new CompletableFuture<>();
CompletableFuture<String> second = new CompletableFuture<>();

CompletableFuture<String> composed =
        first.thenCompose(ignored -> second);

first.complete("ID");
System.out.println(composed.isDone()); // false

second.complete("READY");
System.out.println(composed.join()); // READY
~~~~

### 15.2. Testing exception handling

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> failed = new CompletableFuture<>();
CompletableFuture<String> recovered =
        failed.exceptionally(error -> "fallback");

failed.completeExceptionally(
        new IllegalStateException("simulated failure"));

System.out.println(recovered.join()); // fallback
~~~~

When checking the root exception, call `join` and catch `CompletionException`; for direct cancellation, also catch `CancellationException`. Do not assert merely that "some exception occurred," as that can mask bugs like unexpected `ClassCastException` or `NullPointerException`.

### 15.3. Testing that `allOf` emits only after all inputs complete

~~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> first = new CompletableFuture<>();
CompletableFuture<String> second = new CompletableFuture<>();

CompletableFuture<Void> all =
        CompletableFuture.allOf(first, second);

first.complete("A");
System.out.println(all.isDone()); // false

second.complete("B");
System.out.println(all.isDone()); // true
all.join();
~~~~

### 15.4. Testing timeout handling without relying on real time when possible

To test that a caller **receives a timeout** from an incomplete stage, you can test `get(timeout)` with a small duration; however, wall-clock tests can be flaky under heavy load. For business logic, extract the **timeout error handling** decision into a separate function so it can be tested directly with `CompletableFuture.failedFuture(new TimeoutException(...))`.

~~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeoutException;

CompletableFuture<String> timedOut =
        CompletableFuture.failedFuture(
                new TimeoutException("simulated"));

String display = timedOut
        .exceptionally(error -> "not-available")
        .join();

System.out.println(display); // not-available
~~~~

This example **does not test the JDK's timer mechanism**. It only tests the handling branch once a stage has already completed with a timeout exception. If the application needs to test real deadlines, use an appropriate framework with generous margins rather than assuming `sleep` completes to exact millisecond precision.

### 15.5. State matrix to cover

| Scenario | Expected outcome |
| --- | --- |
| Source incomplete | Dependent `thenApply` has no value yet |
| Source completes normally | Callback receives the exact value |
| Source completes with `null` | Treated as normal; callback must handle per contract |
| Source completes exceptionally | `thenApply` step does not run; error propagates through stage |
| With `exceptionally` | Failure path can turn into fallback value |
| `whenComplete` observing normally | Does not change the value itself |
| `whenComplete` throws when source succeeded | Dependent stage completes exceptionally |
| `thenCompose` returns incomplete stage | Resulting future continues waiting on the second stage |
| `thenCombine` with one source incomplete | Result remains incomplete |
| `allOf` with one failed input | `allOf` completes exceptionally once inputs finish |
| `anyOf` with empty input | Future stays incomplete |
| `get(timeout)` times out | Caller throws `TimeoutException`; source future is not automatically completed |
| `orTimeout` expires | Target future completes exceptionally |
| `completeOnTimeout` expires | Target future completes with fallback value |
| `cancel` before completion | Future enters cancelled state; does not guarantee worker stops |
| Two threads call `complete` concurrently | Only one call succeeds |
| Continuation runs on an executor closed before scheduling | May encounter scheduling error such as `RejectedExecutionException` |

Do not force every test to use a real executor. Use **controllable futures** for outcome rules, and use real concurrent tasks only when testing thread coordination, load, and shutdown.

## 16. Common mistakes in Java 27 applications

| Mistake | Why it is dangerous | How to fix it |
| --- | --- | --- |
| Assuming `supplyAsync` always creates a virtual thread | Default typically uses the common pool | Pass an explicit executor when needed |
| Calling `join()` between async steps | Blocks threads, risks starvation | Use `thenCompose` or `thenCombine` |
| Using `thenApply` for a function returning a future | Creates nested futures | Use `thenCompose` |
| Chaining independent tasks sequentially | Increases total latency | Start both first, then `thenCombine` |
| Expecting `allOf` to return `List<T>` | `allOf` only returns `Void` | Collect each future's value after `allOf` succeeds |
| Treating `anyOf` as guaranteed "first successful" | An exceptionally completed branch can win | Define an explicit race policy |
| Calling `anyOf()` with an empty array then `join` | Can wait indefinitely | Handle empty lists upfront |
| Using `whenComplete` to replace data | It is not a recovery function | Use `handle` or `exceptionally` |
| Catching all exceptions and returning a success value | Masks real failures | Separate infrastructure errors from business state |
| Using `getNow(null) == null` to infer incomplete | `null` can be a valid success result | Use `isDone` and clear result-type policies |
| Assuming `orTimeout` limits only an independent view | It mutates the target future itself | Apply to a dependent copy when isolating limits |
| Assuming timeout stops the computation | Future state and task state are separate | Configure I/O timeouts, cancellation, and resources separately |
| Calling `cancel(true)` assuming the worker is interrupted | `CompletableFuture` does not control workers that way | Use cooperative cancellation on owned tasks |
| Closing executor before async continuations finish | Can reject unscheduled work | Manage lifecycle across the entire pipeline |
| Creating fixed thread pools with unbounded queues and no load control | Queued tasks can accumulate excessively | Appropriate queues/limiters/backpressure |
| Using virtual threads with unbounded incoming requests | Overloads external services | Bound the number of active calls |
| Sharing mutable collections across continuations | Data races and non-reproducible results | Immutable DTOs, defensive copies, synchronization when needed |
| Relying on `ThreadLocal` propagating to all callbacks | Execution context may switch threads | Pass context explicitly or use tested propagation |
| Ignoring exceptions on `Void` futures | Failures may go unobserved | Attach error handling and monitor task outcomes |
| Failing to complete callback-created futures | Clients hang indefinitely | Ensure all callback branches call `complete` or `completeExceptionally` |

## 17. Checklist for designing an asynchronous method

Before shipping, check these questions:

- [ ] Does the method actually represent asynchronous work, or does it just return an already-completed future for interface uniformity?
- [ ] Is the result contract clearly typed, including not-found, `null`, and error cases?
- [ ] Have you distinguished **computing a value** (`supplyAsync`) from **running an action with no return value** (`runAsync`)?
- [ ] Did you choose an executor matching the workload type and resource limits?
- [ ] Can steps be chained via `thenCompose` instead of blocking with `join` mid-pipeline?
- [ ] Are independent tasks started independently and combined appropriately?
- [ ] Is there an explicit exception policy: propagation, result-type mapping, fallback, or bounded retry?
- [ ] What does timeout mean here: caller stops waiting, future completes exceptionally, or fallback value is used?
- [ ] Is there a mechanism to cancel and close **actual underlying work/resources**, not just change future state?
- [ ] If using virtual threads, have you bounded concurrent tasks hitting backends?
- [ ] Which threads can continuations run on, and are callbacks allowed to block?
- [ ] Is there any risk of closing the executor before `*Async` steps are scheduled?
- [ ] Are result data, shared state, and request context safe when handed across threads?
- [ ] Are there deterministic tests covering success, failure, cancellation, timeout, and empty input?
- [ ] Are metrics and error logs present without exposing sensitive data?

## 18. Quick selection guide

| Need | Preferred API or design |
| --- | --- |
| Result is already available | `completedFuture` / `completedStage` |
| Report an asynchronous error immediately | `failedFuture` / `failedStage` |
| Run a `Supplier` on an executor | `supplyAsync(..., executor)` |
| Run a `Runnable` returning no data | `runAsync(..., executor)` |
| Transform a normal value | `thenApply` |
| Transform in a step needing a specific executor | `thenApplyAsync(..., executor)` |
| Depend on a second async task | `thenCompose` |
| Combine two independent results | `thenCombine` |
| Wait for N tasks and collect individual results | `allOf` + read each future after completion |
| Want one result from whichever task finishes first | `anyOf`, accepting that an error may win |
| Recover into a value | `exceptionally` |
| Recover via another async task | `exceptionallyCompose` |
| Handle both success/failure into a new result | `handle` |
| Record metrics/observe without altering result | `whenComplete` |
| Block to get result at a synchronous boundary | `join` or `get` |
| Wait with a time limit without mutating future | `get(timeout, unit)` |
| Mutate the future itself on expiration | `orTimeout` or `completeOnTimeout` |
| High-volume blocking I/O on current JDK | Virtual-thread executor with load control |

## Official references

- [Java SE 27 — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): creation/completion, `join`, `get`, `allOf`, `anyOf`, timeouts, cancellation, `copy`, and `minimalCompletionStage`.
- [Java SE 27 — CompletionStage](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionStage.html): dependency stages, `thenApply`, `thenCompose`, `thenCombine`, `handle`, `whenComplete`, and memory consistency.
- [Java SE 27 — Future](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): `get`, `cancel`, completion state, and results.
- [Java SE 27 — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): `newFixedThreadPool`, `newVirtualThreadPerTaskExecutor`, and executor factories.
- [Java SE 27 — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle, `close`, and shutdown.
- [Java SE 27 — CompletionException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionException.html): error wrapper for continuations.
- [Java SE 27 — CancellationException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CancellationException.html): cancelled state.
- [Java SE 27 — Semaphore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html): limiting tasks inside a permitted resource region.
- [Java SE 27 — StructuredTaskScope (preview)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): referenced for **preview status** distinction; not used in recommended examples in this lesson.

**Conclusion:** `CompletableFuture` in Java 27 lets you treat an unavailable result as **a value with completion state**, enabling pipelines built with `CompletionStage` instead of blocking threads after every step. Use `thenCompose` for sequential dependencies, `thenCombine`/`allOf` for independent tasks, and handle exceptions, timeouts, and cancellation explicitly. Above all, **a completed future does not mean external work has stopped or a transaction has definitely succeeded**. Designing clear executors, resource bounds, lifecycles, and result contracts is what builds a safe, testable, and maintainable asynchronous system.
