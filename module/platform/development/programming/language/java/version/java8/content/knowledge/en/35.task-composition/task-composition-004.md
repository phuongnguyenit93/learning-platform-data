# CompletableFuture.allOf and Collecting Results from Multiple Futures in Java

## 1. Lesson Objectives

When an application needs to perform multiple independent tasks—such as loading a profile, fetching orders, checking permissions, or calling multiple services—`CompletableFuture` allows you to start those asynchronous tasks and compose them into a single pipeline. `CompletableFuture.allOf(...)` is the standard tool to **wait for all given futures to complete**.

However, `allOf` does **not** automatically return a list of each future's value. Its result is `CompletableFuture<Void>`, so "waiting for all and collecting results" requires combining it with `join()`, `thenApply(...)`, or converting each result into an object representing success or failure.

Specific objectives:

1. Understand the exact signature and behavior of `allOf`.
2. Create multiple `CompletableFuture<T>` instances using `completedFuture` or `supplyAsync`; distinguish independent tasks from dependent tasks.
3. Collect `List<T>` in **input order**, regardless of completion order.
4. Write a generic `sequence` utility returning `CompletableFuture<List<T>>`, avoiding unnecessary blocking waits.
5. Combine futures of **different data types** into a typed record/DTO.
6. Distinguish failure of *a single future* from failure of the *allOf aggregate*; handle partial success, fallbacks, and full error reporting.
7. Understand the differences between `join` and `get`, as well as `CompletionException` and `ExecutionException`.
8. Understand wait deadlines, timeouts, cancellation, and why `allOf` **does not automatically stop** running tasks.
9. Handle empty input collections, `null` elements, `null` result values, and resource limits.
10. Test results deterministically without depending on timing, `Thread.sleep`, or thread execution order.

`CompletableFuture` and `allOf` were introduced in **Java 8** and remain current APIs. The complete programs in this lesson use **Java 17+**; APIs introduced after Java 8 are noted explicitly, such as `CompletableFuture.failedFuture` and `orTimeout` from Java 9, and `Stream.toList()` from Java 16. The content uses currently supported capabilities without relying on deprecated APIs.

## 2. Where `allOf` Fits in an Asynchronous Pipeline

Signature:

```java
public static CompletableFuture<Void> allOf(
        CompletableFuture<?>... cfs)
```

*This is an illustrative API declaration, not a standalone program.*

It takes a varargs array of `CompletableFuture<?>`, meaning it can hold futures of different types, and returns **a single aggregate future of type `Void`**.

Key rules to know:

- The aggregate completes **when all input futures have completed**. "Completed" includes succeeding, failing, or being cancelled.
- If **every input succeeds**, the aggregate completes normally with the value `null`.
- If **any input fails**, the aggregate also completes **exceptionally** with a `CompletionException` carrying an error cause; it still serves as a synchronization barrier for all inputs.
- If **no futures are passed**, `allOf()` returns a `CompletableFuture<Void>` already completed normally with `null`.
- `allOf` does **not** carry the `T` results of individual futures. Results must be retrieved from the **component futures themselves** afterward.
- A `null` input array or any `null` future element causes `allOf` to throw `NullPointerException`.

Diagram:

```text
Future<User>   f1 ----------- [User]
                                 \
Future<List>   f2 ------ [List] ----> allOf(f1,f2,f3) -> Future<Void>
                                 /                         |
Future<Boolean> f3 ------------- [true]                   | barrier
                                                           v
                                  Read f1.join(), f2.join(), f3.join()
                                                           |
                                                           v
                                        Combine User + List + Boolean
```

**Why return `Void`?** `allOf` is designed as a *barrier*. It does not dictate how you want to combine differently typed values into a list or object. You can build a `List<T>` when types match, or a `record Dashboard(...)` when types differ.

A common mistake:

```java
CompletableFuture<Void> barrier =
        CompletableFuture.allOf(first, second);

// There is NO List<Result> returned just from barrier.join():
barrier.join(); // receives null on success
```

*The snippet assumes `first` and `second` are already declared. Not a standalone program.*

## 3. Verifying the Barrier: Wait for All, Collect No Values

To understand `allOf`, you do not even need threads yet. Create two incomplete futures, complete each manually, and inspect the state.

Save `AllOfBarrierDemo.java`:

```java
import java.util.concurrent.CompletableFuture;

public class AllOfBarrierDemo {
    public static void main(String[] args) {
        CompletableFuture<String> user =
                new CompletableFuture<>();
        CompletableFuture<Integer> points =
                new CompletableFuture<>();

        CompletableFuture<Void> barrier =
                CompletableFuture.allOf(user, points);

        System.out.println("initialDone = " + barrier.isDone());

        user.complete("Lan");
        System.out.println("afterUser = " + barrier.isDone());

        points.complete(42);
        System.out.println("afterPoints = " + barrier.isDone());

        System.out.println("barrierReturnsNull = " +
                (barrier.join() == null));
        System.out.println("user = " + user.join());
        System.out.println("points = " + points.join());
    }
}
```

Compile and run:

```bash
javac AllOfBarrierDemo.java
java AllOfBarrierDemo
```

Stdout:

```text
initialDone = false
afterUser = false
afterPoints = true
barrierReturnsNull = true
user = Lan
points = 42
```

Observations:

1. `allOf` completes only when **both** `user` and `points` complete.
2. `barrier.join()` does not return `Lan`, `42`, `List<?>`, or a tuple; the normal result is `null`.
3. The component futures still retain their own results.
4. No `Thread.sleep` is needed for testing: barrier behavior can be verified via manual completion, clearly and without flakiness.

`CompletableFuture.complete(value)` only attempts to complete the future with a value. If the future has already finished, subsequent calls do not replace the result (aside from special APIs not needed in this lesson). In the example, `complete` runs synchronously on the calling thread, so print order is deterministic.

## 4. Collecting `List<T>` When All Futures Share the Same Type

Suppose you have a list of `CompletableFuture<String>`. The simplest recipe:

1. Create a `CompletableFuture<?>[]` array for `allOf`.
2. Call `allOf(...).join()` to wait for all.
3. Read each future's result in the order of the original list via `f.join()`.
4. Collect into `List<String>`.

Save `AllOfCollectionDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AllOfCollectionDemo {
    public static void main(String[] args) {
        List<CompletableFuture<String>> futures = List.of(
                CompletableFuture.completedFuture("alpha"),
                CompletableFuture.completedFuture("beta"),
                CompletableFuture.completedFuture("gamma"));

        CompletableFuture<?>[] array =
                futures.toArray(new CompletableFuture<?>[0]);

        CompletableFuture.allOf(array).join();

        List<String> results = futures.stream()
                .map(CompletableFuture::join)
                .toList();

        System.out.println("size = " + results.size());
        System.out.println("results = " + results);
        System.out.println("first = " + results.get(0));
    }
}
```

```bash
javac AllOfCollectionDemo.java
java AllOfCollectionDemo
```

```text
size = 3
results = [alpha, beta, gamma]
first = alpha
```

After the barrier completes **normally**, every component future has already succeeded, so `join` on those futures **does not wait further**. If the barrier fails, `barrier.join()` throws an exception and the result-collection lines below **do not run**. You need a separate strategy to keep partial results; see sections 9–11.

Here `Stream.toList()` is a Java 16+ API, so the code sample requires Java 17+ as stated. If an application still runs on Java 8, replace it with `collect(Collectors.toList())` with the appropriate import; that API **does not guarantee immutability** of the List. `Stream.toList()` returns a list that cannot be modified via `add/remove`.

### 4.1. List Order Is Not Completion Order

`map(CompletableFuture::join)` iterates in the **stream's encounter order** when the source is a `List`. It does not sort by which future finished first. This is an advantage when preserving the correspondence between input and output.

If you need to "process each result as soon as it finishes", that is a different pattern, such as per-future callbacks, a result queue, or a publisher. Do not change the meaning from "wait for all then collect results" to "completion order" unless required.

## 5. `supplyAsync` Actually Runs on an Executor: Do Not Guess Ordering

The examples above used manually completed or already-completed futures. In applications, many async tasks run on an executor:

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(
                () -> loadFromService(), executor);
```

*This snippet requires `loadFromService()` and `executor` to be defined in your application; it does not run standalone.*

Use `supplyAsync` when there is a result; use `runAsync` when the task returns no value (`CompletableFuture<Void>`). When creating many futures, explicitly specify the **executor** and resource limits, especially for blocking I/O.

Save `AllOfAsyncTasksDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class AllOfAsyncTasksDemo {
    public static void main(String[] args) {
        ExecutorService executor =
                Executors.newFixedThreadPool(3);

        try {
            List<Integer> inputs = List.of(3, 1, 2);

            List<CompletableFuture<Integer>> futures =
                    inputs.stream()
                    .map(n -> CompletableFuture.supplyAsync(
                            () -> n * n, executor))
                    .toList();

            CompletableFuture.allOf(
                    futures.toArray(
                            new CompletableFuture<?>[0]))
                    .join();

            List<Integer> squares = futures.stream()
                    .map(CompletableFuture::join)
                    .toList();

            System.out.println("inputs = " + inputs);
            System.out.println("squares = " + squares);
        } finally {
            executor.shutdown();
        }
    }
}
```

```bash
javac AllOfAsyncTasksDemo.java
java AllOfAsyncTasksDemo
```

```text
inputs = [3, 1, 2]
squares = [9, 1, 4]
```

The three computations may finish in any order depending on the scheduler, yet the printed output still matches `inputs`. Do not print thread names or wall-clock times if you want deterministic stdout.

**Resource management:** the executor must have a proper lifecycle mechanism. The example uses `finally` to call `shutdown()` and runs only short computations; in long-running applications, consider `awaitTermination`, cancellation requests, error handling, and graceful shutdown per contract. Do not use an unbounded pool for thousands of requests waiting on I/O.

### 5.1. The Default Executor Is Not Optimal for Every Workload

Overloads of `supplyAsync` without an executor typically use `ForkJoinPool.commonPool()` (with JDK-defined fallback details). The common pool suits many short CPU-bound tasks but may be unsuitable for long blocking I/O. Systems can use an application-managed executor, limit concurrency per downstream service, and enforce timeouts per request budget.

**`allOf` does not schedule tasks.** It only tracks the futures you provide. Starting the tasks, thread count, and concurrency limits are the responsibility of the task/executor creator or async client.

## 6. Turning allOf Into `CompletableFuture<List<T>>`: The `sequence` Function

In business code, to continue a pipeline **without blocking the calling thread** by calling `join()` immediately, return a typed **aggregate future**:

```text
List<CompletableFuture<T>>
              |
              v
allOf(futures...) -> CompletableFuture<Void>
              |
           thenApply
              |
              v
join each future (all are already done if barrier succeeded)
              |
              v
CompletableFuture<List<T>>
```

Note: `thenApply` runs only when `allOf` completes normally. If one future fails, the `sequence` future also fails; it does **not** automatically return the remaining results.

Save `AllOfSequenceDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AllOfSequenceDemo {
    public static <T> CompletableFuture<List<T>> sequence(
            List<CompletableFuture<T>> futures) {

        CompletableFuture<Void> barrier =
                CompletableFuture.allOf(
                        futures.toArray(
                                new CompletableFuture<?>[0]));

        return barrier.thenApply(ignored ->
                futures.stream()
                        .map(CompletableFuture::join)
                        .toList());
    }

    public static void main(String[] args) {
        CompletableFuture<String> first =
                new CompletableFuture<>();
        CompletableFuture<String> second =
                new CompletableFuture<>();

        CompletableFuture<List<String>> together =
                sequence(List.of(first, second));

        System.out.println("before = " + together.isDone());

        second.complete("B");
        System.out.println("afterSecond = " +
                together.isDone());

        first.complete("A");
        System.out.println("result = " + together.join());

        CompletableFuture<List<String>> empty =
                sequence(List.of());
        System.out.println("empty = " + empty.join());
    }
}
```

```bash
javac AllOfSequenceDemo.java
java AllOfSequenceDemo
```

```text
before = false
afterSecond = false
result = [A, B]
empty = []
```

**Why call `join` inside `thenApply`?** The callback runs only after `allOf` completes normally, so the component futures are already done; `join` here only **reads the result** without waiting on running work. This pattern is safer than putting multiple `join` calls inside a task that occupies a thread of the very executor needed to run those tasks.

**Note on the input List:** the example assumes the input list is not mutated while running. If a caller passes a mutable list and modifies it between calling `allOf` and the `thenApply` callback, the list used to build the barrier may differ from the list iterated to collect results. In reusable code, take a snapshot `new ArrayList<>(futures)` (and check for nulls) before creating the barrier, then use the snapshot inside the callback.

**Note on null:** `Stream.toList()` accepts `null` elements. If a future completes normally with `null`, the result list can contain `null`; calling `List.copyOf(results)` would reject it because `List.copyOf` disallows null elements. Define the result data contract clearly.

## 7. Collecting Differently Typed Futures with a DTO or Record

`CompletableFuture.allOf(...)` accepts `CompletableFuture<?>`, so it can wait on `CompletableFuture<String>`, `CompletableFuture<List<String>>`, and `CompletableFuture<Boolean>` together. Do not force those values into `List<Object>` when the domain has explicit types: a record/DTO lets the compiler catch type errors.

Save `AllOfDashboardDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AllOfDashboardDemo {
    record Dashboard(
            String username,
            int roleCount,
            boolean active) {
    }

    public static void main(String[] args) {
        CompletableFuture<String> user =
                CompletableFuture.completedFuture("Linh");
        CompletableFuture<List<String>> roles =
                CompletableFuture.completedFuture(
                        List.of("editor", "viewer"));
        CompletableFuture<Boolean> active =
                CompletableFuture.completedFuture(true);

        CompletableFuture<Dashboard> dashboard =
                CompletableFuture.allOf(user, roles, active)
                .thenApply(ignored -> new Dashboard(
                        user.join(),
                        roles.join().size(),
                        active.join()));

        System.out.println("dashboard = " +
                dashboard.join());
    }
}
```

```bash
javac AllOfDashboardDemo.java
java AllOfDashboardDemo
```

```text
dashboard = Dashboard[username=Linh, roleCount=2, active=true]
```

`record` became a standard feature in Java 16 and works on Java 17+. On Java 8, you can replace the record with an immutable POJO.

**Do not assume `allOf` "stores" the values.** It does not hold them in its `Void` type. The callback reads `user.join()`, `roles.join()`, and `active.join()` from the component futures directly.

### 7.1. When Is `thenCombine` Simpler?

If there are only **two** successful futures to merge, `thenCombine` provides a callback that receives both typed values directly:

```java
CompletableFuture<String> user =
        CompletableFuture.completedFuture("Linh");
CompletableFuture<Integer> count =
        CompletableFuture.completedFuture(2);

CompletableFuture<String> label =
        user.thenCombine(count,
                (name, n) -> name + ": " + n);
```

*This snippet is syntactically complete as expressions but lacks a class/`main`; requires importing `CompletableFuture`. `label.join()` returns `"Linh: 2"`.*

Use `thenCombine` when there are two fixed branches; `allOf` shines when you have a **dynamic list of N futures** or three or more branches needing a shared barrier. `thenCompose` is for **data dependencies**: task B is created only once A has a value. These purposes are not interchangeable.

## 8. What Happens to `allOf` When a Future Fails?

By Java's contract:

- If any future completes exceptionally, `allOf` also completes exceptionally **after all futures have completed**.
- When calling `join` on the aggregate, you typically see `CompletionException` with the root cause inside `getCause()`.
- `allOf` does **not automatically "fail-fast cancel"** the remaining futures, nor does it turn errors into normal values.
- If **multiple** futures fail, **there is no guarantee you will retrieve all exceptions from `allOf` alone**; its cause represents one failure. To get all of them, observe each future individually.
- One future completing exceptionally does **not** automatically fail other futures if they are independent.

Save `AllOfFailureDemo.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class AllOfFailureDemo {
    public static void main(String[] args) {
        CompletableFuture<String> failed =
                CompletableFuture.failedFuture(
                        new IllegalStateException("remote error"));
        CompletableFuture<String> pending =
                new CompletableFuture<>();

        CompletableFuture<Void> barrier =
                CompletableFuture.allOf(failed, pending);

        System.out.println("beforeSibling = " +
                barrier.isDone());

        pending.complete("fallback-independent");
        System.out.println("afterSibling = " +
                barrier.isDone());
        System.out.println("exceptional = " +
                barrier.isCompletedExceptionally());

        try {
            barrier.join();
            System.out.println("unexpected");
        } catch (CompletionException e) {
            System.out.println("cause = " +
                    e.getCause().getClass().getSimpleName());
        }

        System.out.println("siblingValue = " +
                pending.join());
    }
}
```

```bash
javac AllOfFailureDemo.java
java AllOfFailureDemo
```

```text
beforeSibling = false
afterSibling = true
exceptional = true
cause = IllegalStateException
siblingValue = fallback-independent
```

`CompletableFuture.failedFuture` was added in Java 9; on Java 8, you can create `new CompletableFuture<T>()` and call `completeExceptionally(exception)` to build the equivalent case.

**Do not write** `allOf(futures...).join(); futures.stream().map(join)...` if the system must preserve results from successful tasks when one task fails. The first statement will throw and skip the collection step. When partial success is required, use the dedicated pattern in section 9.

## 9. Collecting Both Successes and Errors from Each Future

A reliable pattern for **best-effort bulk processing** is transforming each future into a future **returning a data-oriented outcome**, for example:

```text
CompletableFuture<T>
     |
     +--- success --------> Outcome(id, value, null)
     |
     +--- exception ------> Outcome(id, null, error)
     |
  handle((value,error) -> Outcome(...))
     |
CompletableFuture<Outcome<T>>
```

Because the `handle` callback catches both states and **returns a normal value** (unless the handler itself throws), these normalized futures complete successfully regardless of whether the original task succeeded or failed. `allOf` over them then lets you collect the **complete list of outcomes**. This approach also preserves the **task ID → result/error** mapping.

Save `AllOfOutcomesDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AllOfOutcomesDemo {
    record Outcome(
            String taskId,
            String value,
            Throwable error) {
        boolean success() {
            return error == null;
        }
    }

    public static void main(String[] args) {
        List<CompletableFuture<String>> raw = List.of(
                CompletableFuture.completedFuture("A"),
                CompletableFuture.failedFuture(
                        new IllegalStateException("not found")),
                CompletableFuture.completedFuture("C"));

        List<CompletableFuture<Outcome>> normalized =
                new ArrayList<>();

        for (int i = 0; i < raw.size(); i++) {
            final String taskId = "task" + (i + 1);
            normalized.add(raw.get(i).handle(
                    (value, error) ->
                            new Outcome(taskId, value, error)));
        }

        CompletableFuture<List<Outcome>> combined =
                CompletableFuture.allOf(
                        normalized.toArray(
                                new CompletableFuture<?>[0]))
                .thenApply(ignored -> normalized.stream()
                        .map(CompletableFuture::join)
                        .toList());

        List<Outcome> results = combined.join();

        System.out.println("successCount = " +
                results.stream()
                        .filter(Outcome::success)
                        .count());
        System.out.println("failureCount = " +
                results.stream()
                        .filter(o -> !o.success())
                        .count());
        System.out.println("summary = " +
                results.stream().map(o ->
                        o.taskId() + ":" +
                        (o.success()
                                ? o.value()
                                : o.error().getClass()
                                        .getSimpleName()))
                        .toList());
    }
}
```

```bash
javac AllOfOutcomesDemo.java
java AllOfOutcomesDemo
```

```text
successCount = 2
failureCount = 1
summary = [task1:A, task2:IllegalStateException, task3:C]
```

### 9.1. Limitations of the `handle` Pattern

- If the handler itself throws an exception, the normalized future **can still fail**, causing the aggregate to fail.
- `error` is sometimes the direct exception and sometimes wrapped in `CompletionException`. When classifying business errors, write an intentional unwrap helper; do not print full stack traces into public responses.
- A `null` `value` does not automatically mean failure: a future can complete **successfully with null**. Use `error == null` or an explicit status field to distinguish them.
- Only log and expose permitted error details and messages; sensitive details inside downstream exceptions must not leak through APIs.
- When multiple tasks access resources concurrently, do not mutate an `ArrayList` concurrently from multiple handlers. In the example above, the list is **built on the main thread** before waiting; each handler only instantiates an object rather than pushing into a shared mutable collection. That avoids race conditions.

You can define a generic `Outcome<T>` to preserve the result type, or use `record Result<T>(T value, Throwable error)`. Choosing the result representation is part of the domain contract.

## 10. `exceptionally`, `handle`, `whenComplete`: Differences Before allOf

All three methods relate to errors, but they are not equivalent:

| Method | When does it run? | Changes result? | Typical usage |
| --- | --- | --- | --- |
| `exceptionally(fn)` | Only when stage fails | Yes: returns fallback value of same type `T` | Recover a task |
| `handle((value,error) -> ...)` | Both success and failure | Yes: can convert `T` to `U` | Create `Outcome`, record status |
| `whenComplete((value,error) -> ...)` | Both success and failure | By contract used for observation, does not recover source value/error | Logging/metrics/tracing |

If `whenComplete` itself throws an exception, the returned stage follows specific error precedence rules. Do not use it as a "recovery fallback"; use `exceptionally` or `handle`.

Save `AllOfRecoveryDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicInteger;

public class AllOfRecoveryDemo {
    public static void main(String[] args) {
        CompletableFuture<String> failed =
                CompletableFuture.failedFuture(
                        new IllegalArgumentException("bad input"));

        AtomicInteger observed = new AtomicInteger();

        CompletableFuture<String> observedStage =
                failed.whenComplete(
                        (value, error) ->
                                observed.incrementAndGet());

        CompletableFuture<String> recovered =
                failed.exceptionally(error -> "FALLBACK");

        CompletableFuture<String> healthy =
                CompletableFuture.completedFuture("OK");

        CompletableFuture.allOf(
                recovered, healthy).join();

        System.out.println("results = " +
                List.of(recovered.join(), healthy.join()));
        System.out.println("observed = " + observed.get());

        try {
            observedStage.join();
            System.out.println("unexpected");
        } catch (CompletionException e) {
            System.out.println("observedStillFailed = true");
        }
    }
}
```

```bash
javac AllOfRecoveryDemo.java
java AllOfRecoveryDemo
```

```text
results = [FALLBACK, OK]
observed = 1
observedStillFailed = true
```

**Business considerations:** fallbacks may be acceptable in search-suggestion systems where one failing source should not break the whole screen. For payments, authentication, or order placement, turning an error into "successful" data can be dangerous. Design an *all-or-nothing*, *best-effort*, or *partial success* policy before choosing recovery behavior.

### 10.1. Errors During Future Creation

If you run a function that throws **before** returning a `CompletableFuture`, `allOf` has not been called yet and the error is **synchronous**. For instance, `buildFuture(id)` might throw immediately during input validation, unlike a future created successfully that later calls `completeExceptionally`. For bulk requests, decide clearly where synchronous exceptions are converted to `failedFuture` (Java 9+) or surfaced immediately to the caller; do not assume every exception arrives as a failed future.

## 11. How Do `join()` and `get()` Differ?

After `allOf`, two methods are commonly used:

- `join()`: waits and retrieves the value; asynchronous exceptions are usually wrapped in **unchecked `CompletionException`** (when a future is cancelled directly, you may also see `CancellationException`).
- `get()`: follows `Future`, waits and retrieves the value; can throw **checked `InterruptedException`**, **`ExecutionException`**, and `CancellationException` on cancellation.
- `get(timeout, unit)`: only limits **the caller's wait time**, throwing `TimeoutException` if incomplete; it **does not automatically complete exceptionally or cancel the future**.
- `join()` has no timeout overload like `get(timeout,unit)`. It can be paired with `orTimeout` (Java 9+), provided you understand the state mutation semantics discussed in section 12.

Save `AllOfGetJoinDemo.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

public class AllOfGetJoinDemo {
    public static void main(String[] args) {
        CompletableFuture<String> failed =
                CompletableFuture.failedFuture(
                        new IllegalStateException("failure"));

        try {
            failed.join();
            System.out.println("unexpected join");
        } catch (CompletionException e) {
            System.out.println("joinCause = " +
                    e.getCause().getClass().getSimpleName());
        }

        try {
            failed.get();
            System.out.println("unexpected get");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.out.println("interrupted");
        } catch (ExecutionException e) {
            System.out.println("getCause = " +
                    e.getCause().getClass().getSimpleName());
        }
    }
}
```

```bash
javac AllOfGetJoinDemo.java
java AllOfGetJoinDemo
```

```text
joinCause = IllegalStateException
getCause = IllegalStateException
```

In code handling `InterruptedException`, **restore the interrupt flag** or propagate the exception upward per contract rather than swallowing the thread's cancellation signal.

**Do not** force every exception from `join` into `CompletionException`: when a `CompletableFuture` is cancelled directly, `join` can throw `CancellationException`, a different unchecked exception.

## 12. Timeouts: Distinguishing Wait Limits from Future State

`CompletableFuture.allOf(...)` has no timeout parameter. There are several ways to manage deadlines:

1. `all.get(timeout, TimeUnit.MILLISECONDS)`: limits **how long the caller waits**; the futures may keep running, and the aggregate does not complete exceptionally due to this timeout.
2. `all.orTimeout(timeout, unit)` (Java 9+): **completes the aggregate itself exceptionally** if it is not done before the deadline. The method returns **the same instance it was called on**, not an independent future.
3. `child.orTimeout(timeout, unit)`: affects **that child future itself** on timeout, without interrupting/cancelling underlying physical work by default.
4. `completeOnTimeout(value, timeout, unit)` (Java 9+): completes the future itself with a **fallback value** on expiration.
5. In production systems, network/database client timeouts, request cancellation, and resource limits must be configured at the **task layer** itself, not only on the `CompletableFuture` wrapper.

Save `AllOfTimeoutDemo.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class AllOfTimeoutDemo {
    public static void main(String[] args) {
        CompletableFuture<String> slow =
                new CompletableFuture<>();
        CompletableFuture<Void> aggregate =
                CompletableFuture.allOf(slow);

        aggregate.orTimeout(0, TimeUnit.MILLISECONDS);

        try {
            aggregate.join();
            System.out.println("unexpected");
        } catch (CompletionException e) {
            System.out.println("aggregateCause = " +
                    e.getCause().getClass().getSimpleName());
        }

        System.out.println("slowStillPending = " +
                !slow.isDone());

        CompletableFuture<String> separate =
                new CompletableFuture<>();

        try {
            separate.get(0, TimeUnit.MILLISECONDS);
            System.out.println("unexpected get");
        } catch (TimeoutException e) {
            System.out.println("getTimedOut = true");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.out.println("interrupted");
        } catch (java.util.concurrent.ExecutionException e) {
            System.out.println("failed");
        }

        System.out.println("getDidNotCompleteFuture = " +
                !separate.isDone());
    }
}
```

```bash
javac AllOfTimeoutDemo.java
java AllOfTimeoutDemo
```

```text
aggregateCause = TimeoutException
slowStillPending = true
getTimedOut = true
getDidNotCompleteFuture = true
```

`orTimeout(0, ...)` is used in the example to create a deterministic timeout, not as a timer-precision benchmark. Most importantly: the aggregate failed due to timeout while `slow` **remains pending**. If it actually represents an I/O call, the application needs a separate mechanism to control that I/O.

**Avoid the mistake:** calling `allOf(...).orTimeout(...).exceptionally(...)` and assuming all tasks have stopped consuming CPU, threads, or connections. A stage timeout does not equate to closing a socket or cancelling a database query.

### 12.1. Overall Timeout vs. Per-Task Timeout

There are two distinct contracts:

- **Overall deadline:** "The whole report must finish within 2 seconds" → timeout on the aggregate.
- **Per-component deadline:** "Each service gets at most 400 ms" → individual timeout or deadline per future/request.

When a few tasks time out yet the product still wants partial success, convert each task's exception/timeout into an `Outcome` via `handle` and run `allOf` over the outcomes. Account for the total request budget: do not wait sequentially on each future with its full timeout, or you may exceed the overall deadline.

## 13. Cancellation: Cancelling the Aggregate Does Not Cancel Every Task

`CompletableFuture.cancel(boolean)` is not a guaranteed thread-interruption protocol. Per the `CompletableFuture` Javadoc, `mayInterruptIfRunning` **has no effect** in this implementation because interrupts are not used to control its processing. Cancellation is an exceptional completion with `CancellationException`.

Specifically:

- `allOf(a,b).cancel(true)` transitions the **aggregate** to the cancelled state (if not already completed).
- It **does not call cancel** on `a` and `b`.
- If a child future is cancelled, the aggregate may complete exceptionally once the other futures also finish.
- To cancel actual work, you must know what the task, executor, network client, or cancellation token supports. Cancelling a `CompletableFuture` alone does not always stop work that has already started.

Save `AllOfCancellationDemo.java`:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class AllOfCancellationDemo {
    public static void main(String[] args) {
        CompletableFuture<String> first =
                new CompletableFuture<>();
        CompletableFuture<String> second =
                new CompletableFuture<>();

        CompletableFuture<Void> aggregate =
                CompletableFuture.allOf(first, second);

        System.out.println("cancelAggregate = " +
                aggregate.cancel(true));
        System.out.println("childrenCancelled = " +
                first.isCancelled() + "," +
                second.isCancelled());

        first.complete("A");
        second.complete("B");

        System.out.println("childrenValues = " +
                first.join() + "," + second.join());
        System.out.println("aggregateCancelled = " +
                aggregate.isCancelled());

        CompletableFuture<String> child =
                new CompletableFuture<>();
        CompletableFuture<String> sibling =
                CompletableFuture.completedFuture("OK");
        CompletableFuture<Void> secondAggregate =
                CompletableFuture.allOf(child, sibling);

        child.cancel(false);

        try {
            secondAggregate.join();
            System.out.println("unexpected");
        } catch (CompletionException e) {
            System.out.println("childCancelCause = " +
                    e.getCause().getClass().getSimpleName());
        }

        try {
            aggregate.join();
            System.out.println("unexpected aggregate join");
        } catch (CancellationException e) {
            System.out.println("directCancelThrows = " +
                    e.getClass().getSimpleName());
        }
    }
}
```

```bash
javac AllOfCancellationDemo.java
java AllOfCancellationDemo
```

```text
cancelAggregate = true
childrenCancelled = false,false
childrenValues = A,B
aggregateCancelled = true
childCancelCause = CancellationException
directCancelThrows = CancellationException
```

For bulk workflows that truly need to stop, cancellation/deadlines typically must be propagated down to I/O APIs or tasks alongside a resource-reclamation policy. Do not promise that "`cancel(true)` interrupts every started supplier" if the application only uses `CompletableFuture`.

## 14. Empty Sets, Null Elements, and Null Results

Three cases that are easy to confuse:

**Empty input set:** `CompletableFuture.allOf()` returns a normally completed future whose `join()` returns `null`. This is convenient for a `sequence(emptyList)` helper returning an empty list.

**Null input future:** `allOf` rejects a null array or null elements. `NullPointerException` is thrown immediately at call time rather than producing a future completed exceptionally later.

**Future succeeding with a null value:** `CompletableFuture.completedFuture(null)` is completely valid. A future with value `null` is still considered **successful**, and `allOf` does not throw an exception just because a value is null.

Save `AllOfEdgeCasesDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AllOfEdgeCasesDemo {
    public static void main(String[] args) {
        CompletableFuture<Void> empty =
                CompletableFuture.allOf();

        System.out.println("emptyDone = " + empty.isDone());
        System.out.println("emptyValueNull = " +
                (empty.join() == null));

        CompletableFuture<String> missingValue =
                CompletableFuture.completedFuture(null);
        CompletableFuture<String> present =
                CompletableFuture.completedFuture("OK");

        CompletableFuture.allOf(
                missingValue, present).join();

        List<String> results = List.of(
                missingValue, present).stream()
                .map(CompletableFuture::join)
                .toList();

        System.out.println("results = " + results);
        System.out.println("firstIsNull = " +
                (results.get(0) == null));

        try {
            CompletableFuture.allOf(
                    present, (CompletableFuture<?>) null);
            System.out.println("unexpected null future");
        } catch (NullPointerException e) {
            System.out.println("nullFutureRejected = true");
        }

        try {
            List.copyOf(results);
            System.out.println("unexpected copy");
        } catch (NullPointerException e) {
            System.out.println("copyOfRejectsNull = true");
        }
    }
}
```

```bash
javac AllOfEdgeCasesDemo.java
java AllOfEdgeCasesDemo
```

```text
emptyDone = true
emptyValueNull = true
results = [null, OK]
firstIsNull = true
nullFutureRejected = true
copyOfRejectsNull = true
```

**Do not use `result == null` to classify a failed task.** Failure is exceptional completion; a success can have a null value. If the domain rejects nulls, check before building the final value and attach a clear domain error.

Another caveat: `CompletableFuture.anyOf()` with **no inputs** returns an **incomplete** future, unlike empty `allOf()`; do not call `join` on it if nothing else can complete it.

## 15. Bounding Concurrency When N Is Large: allOf Provides No Backpressure

A deceptively simple pattern:

```java
List<CompletableFuture<Response>> futures = ids.stream()
        .map(id -> CompletableFuture.supplyAsync(
                () -> fetch(id), executor))
        .toList();
CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0])).join();
```

*This snippet requires `Response`, `fetch`, `ids`, and `executor` from your application; not standalone.*

If `ids` has 100,000 elements, creating 100,000 futures and submitting work too fast can fill queues, spike memory, overload downstream services, or exhaust connections. **`allOf` provides no concurrency limit or backpressure.**

Practical strategies:

- Split into bounded **batches**, waiting for each batch to finish before starting the next.
- Bound tasks with a **bounded executor/queue** or a semaphore with proper permit acquisition and release.
- Use an async client with appropriate connection pooling, rate limiting, and timeouts.
- If data should stream without piling up in RAM, consider a publisher/subscriber model instead of building a huge collection upfront.
- Check the failure policy: should one failing batch stop subsequent batches or continue producing outcomes?

Save `AllOfBatchingDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class AllOfBatchingDemo {
    public static void main(String[] args) {
        ExecutorService executor =
                Executors.newFixedThreadPool(2);

        try {
            List<Integer> work = List.of(1, 2, 3, 4, 5);
            int batchSize = 2;

            CompletableFuture<List<Integer>> chain =
                    CompletableFuture.completedFuture(List.of());

            for (int from = 0; from < work.size();
                 from += batchSize) {

                List<Integer> batch = List.copyOf(
                        work.subList(
                                from,
                                Math.min(from + batchSize,
                                        work.size())));

                chain = chain.thenCompose(previous -> {
                    List<CompletableFuture<Integer>> active =
                            batch.stream()
                            .map(n -> CompletableFuture.supplyAsync(
                                    () -> n * n, executor))
                            .toList();

                    return CompletableFuture.allOf(
                            active.toArray(
                                    new CompletableFuture<?>[0]))
                            .thenApply(ignored -> {
                                List<Integer> next =
                                        new ArrayList<>(previous);
                                active.forEach(f ->
                                        next.add(f.join()));
                                return List.copyOf(next);
                            });
                });
            }

            System.out.println("squares = " +
                    chain.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

```bash
javac AllOfBatchingDemo.java
java AllOfBatchingDemo
```

```text
squares = [1, 4, 9, 16, 25]
```

In this example, at most two futures per batch are created at a time; the next batch is created only after the previous batch completes. The two-thread executor provides an **additional bounding layer**, though real queue/connection control also depends on downstream work.

This is a pedagogical example using simple multiplication, not a general-purpose batching library. If a future in a batch fails, `chain` fails and later batches are **not created** by `thenCompose`. If "best-effort continuation" is required, combine `handle`/`Outcome` so the error policy does not halt all remaining batches.

### 15.1. Avoiding Self-Inflicted Thread Starvation and Deadlock

A design bug: submitting a task **to a single-thread executor**, where that task calls `join` waiting on other tasks **that must also run on that same executor**, while the sole thread is blocked. With no free thread in the queue, the program can hang.

**Compose dependencies using `thenApply`, `thenCompose`, and `allOf`** instead of submitting a task just to block waiting on the same executor. Calling `join` after a normally completed barrier reads results without waiting. Offload CPU-heavy callbacks from I/O completion threads using an appropriate executor if needed.

Callbacks **without the Async suffix** such as `thenApply` may run on the thread that just completed the stage or another thread calling a completion method per contract. Do not assume they automatically run on a dedicated worker thread.

## 16. Testing Completion Order Using Manually Controlled Futures

Asynchronous unit tests should not rely on `Thread.sleep(100)` hoping threads finish in a desired order. Use incomplete `CompletableFuture` instances and call `complete` in a **test-controlled order**.

Save `AllOfDeterministicTestDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AllOfDeterministicTestDemo {
    public static void main(String[] args) {
        CompletableFuture<String> a = new CompletableFuture<>();
        CompletableFuture<String> b = new CompletableFuture<>();
        CompletableFuture<String> c = new CompletableFuture<>();

        CompletableFuture<List<String>> combined =
                CompletableFuture.allOf(a, b, c)
                .thenApply(ignored ->
                        List.of(a.join(), b.join(), c.join()));

        c.complete("C");
        System.out.println("afterC = " + combined.isDone());

        a.complete("A");
        System.out.println("afterA = " + combined.isDone());

        b.complete("B");
        System.out.println("afterB = " + combined.isDone());

        System.out.println("resultOrder = " +
                combined.join());
    }
}
```

```bash
javac AllOfDeterministicTestDemo.java
java AllOfDeterministicTestDemo
```

```text
afterC = false
afterA = false
afterB = true
resultOrder = [A, B, C]
```

Even though the completion order is **C → A → B**, the output order remains **A → B → C** matching the input order. The test also confirms the aggregate is not done when only one or two futures have completed.

You can extend tests with `completeExceptionally` to verify failure behavior, with `cancel` to verify aggregate and child states, and with `get(timeout)`/`orTimeout(0)` to check deadlines **without sleep**. For business logic, do not stop at testing `isDone`; assert results, exception types, task IDs, and partial-success policies.

## 17. Comparison with `anyOf`, `thenCombine`, and `thenCompose`

| API | Relationship between tasks | Result value | When to use |
| --- | --- | --- | --- |
| `allOf(f1, ..., fn)` | Waits for **all to complete** | `CompletableFuture<Void>` | Barrier for multiple independent tasks |
| `anyOf(f1, ..., fn)` | Completes when **one** input completes, possibly with error | `CompletableFuture<Object>` | First completed result per contract, not synonymous with "first success" |
| `f1.thenCombine(f2, fn)` | Waits for **two** tasks to succeed | `CompletableFuture<R>` | Combining two typed values |
| `f1.thenCompose(value -> f2(value))` | Next task **depends** on previous result | `CompletableFuture<R>` | Chain of dependent operations |
| `f.thenApply(fn)` | Transforms result of one stage | `CompletableFuture<R>` | Mapping after allOf or a single future |
| `f.handle(fn)` | Observes both success and failure and produces a new result | `CompletableFuture<R>` | Collecting outcomes, error policies |
| `f.exceptionally(fn)` | Produces a replacement value on error | `CompletableFuture<T>` | Fallback when permitted |

**Do not confuse `anyOf` with "first successful future"**: an early-failing future can cause `anyOf` to fail immediately with that failure, even if the remaining futures succeed later. `anyOf` also does not automatically cancel unfinished futures.

**Do not use `allOf` to run branches that have real dependencies**. If B needs data from A, starting B before A completes can be logically wrong or wasteful. Use `thenCompose` when B depends on A, and only use `allOf` for branches that are independent or already validly constructed.

### 17.1. When Do You Not Need `allOf`?

If `userFuture` and `rolesFuture` are two fixed branches, `thenCombine` can be shorter and more type-safe than `allOf`. With only **one future**, `thenApply` can transform the value directly. If you need to process each result as it arrives without waiting for all, use callbacks/streams/queues as appropriate. `allOf` excels when you need a **shared completion barrier** and a possibly dynamic list of N tasks.

## 18. Result-Collecting Functions in Applications: Choosing the Right Contract

Before writing a `sequence(...)` helper for a real project, define:

**Input:**
- Can the list of futures be empty?
- Should null future elements be accepted? Usually reject early.
- Could the list be mutated while the pipeline is still running? Take a snapshot.
- Should input order or completion order be preserved?

**Output:**
- Can the result List contain `null`?
- Does the List need to be immutable? `Stream.toList()` returns an unmodifiable list.
- Does one future's error fail the whole operation or return partial success?
- Do original keys/IDs need to be retained to correlate errors?

**Timing and resources:**
- Overall timeout or per-task timeout?
- Should actual work be cancelled when the caller stops waiting?
- How many tasks are created concurrently?
- Do the executor and I/O client bound queues/rates/connections?

**Observability and testing:**
- Are there trace IDs and per-task statuses?
- Are supplier exceptions, callback exceptions, and cancellations tested?
- Are empty inputs, null values, duplicate IDs, and multiple failures tested?
- Is batch latency measured in appropriate units without relying on varying stdout?

This is a core part of asynchronous design. "Collecting results from multiple futures" is not just a `toList()` call: it is a contract covering **all-or-nothing**, **partial success**, **deadlines**, **ordering**, and **resources**.

## 19. Common Mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Thinking `allOf` returns `List<T>` | Signature returns `CompletableFuture<Void>` | Add `thenApply`/a sequence helper |
| Calling `allOf(...).join()` assuming it cannot fail | A child future can complete exceptionally | Catch exceptions or normalize via `handle` |
| Reading individual futures in callbacks before barrier | `join` may block if a future is not done | Wait for barrier or compose stages |
| Thinking `allOf` failing ⇒ siblings were cancelled | No automatic cancellation | Manage tasks and cancellation separately |
| Thinking `allOf` fails fast when first task fails | Aggregate completes once all inputs complete | Design fail-fast explicitly if needed |
| Checking only `allOf`'s cause to get **every** error | Aggregate carries only one exceptional cause | `handle` each future into an Outcome |
| Putting `null` into the future array | `allOf` throws NPE | Validate inputs |
| Treating a `null` result as a failure | A null value can be a successful completion | Distinguish by status/error |
| Assuming completion order = result order | List stream iterates in input order | Keep index/id or follow contract order |
| Calling `List.copyOf` on results containing null | Throws `NullPointerException` | Reject nulls or use a null-permitting List |
| Thinking `orTimeout` stops I/O tasks | Only completes the future per timeout policy | Cancel/timeout at the real I/O layer |
| Thinking `get(timeout)` fails the future | Only bounds caller waiting | Distinguish get vs orTimeout |
| Using `cancel(true)` expecting supplier interruption | `CompletableFuture` does not use interrupt for control | Dedicated cancellation token/client contract |
| Using `exceptionally` as fallback where disallowed | Turns errors into fake success | Apply domain policy |
| Printing stdout from each thread and asserting order | Thread scheduler is non-deterministic | Print only after collecting or test by ID |
| Submitting too many unbounded tasks to commonPool | Can overload queues/memory | Executor/batching/backpressure |
| Blocking `join` on the sole worker needed by those tasks | Starvation or deadlock | Compose stages, separate executors |
| Using Java 16/9 APIs while calling it pure Java 8 | `Stream.toList`/`failedFuture`/`orTimeout` absent in Java 8 | Note version and use equivalent APIs if needed |

## 20. Practice Exercises

**Exercise 1 — Collect results in input order.** Create three `CompletableFuture<Integer>` instances for `4, 2, 3`. Explain why after `allOf` and `stream().map(join)` the results follow input order even if the third future completes first.

**Exercise 2 — Write a typed helper.** Create `static <T> CompletableFuture<List<T>> sequence(List<CompletableFuture<T>> input)`. Test when the list is empty, when all three succeed, and when one future fails.

**Exercise 3 — Partial success.** A batch has three futures; the second fails. Collect the two successful values and the error info of the second without failing the final aggregate stage. Use `handle`/`Outcome`.

**Exercise 4 — Timeout/cancellation.** Create an incomplete future and wrap it in `allOf`. Call `orTimeout(0, TimeUnit.MILLISECONDS)`. Verify the child future remains pending. Explain how to handle it if it corresponds to an open HTTP request.

**Exercise 5 — Bounding concurrent work.** Given 5 tasks, allow at most 2 active tasks per batch. Use batches of 2, 2, 1 and `thenCompose`. Explain what happens if one batch fails.

**Exercise 6 — Do not mix up `allOf` and `thenCompose`.** Given two independent tasks A and B, while C must use A's result. Design the pipeline so B runs concurrently with A, C starts only after A, and the report is returned only after both B and C finish.

### 20.1. Runnable Solution for Exercise 1

Save `AllOfPractice.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AllOfPractice {
    public static void main(String[] args) {
        CompletableFuture<Integer> first =
                new CompletableFuture<>();
        CompletableFuture<Integer> second =
                new CompletableFuture<>();
        CompletableFuture<Integer> third =
                new CompletableFuture<>();

        List<CompletableFuture<Integer>> futures =
                List.of(first, second, third);

        CompletableFuture<List<Integer>> sum =
                CompletableFuture.allOf(
                        futures.toArray(
                                new CompletableFuture<?>[0]))
                .thenApply(ignored -> futures.stream()
                        .map(CompletableFuture::join)
                        .toList());

        third.complete(9);
        first.complete(16);
        second.complete(4);

        List<Integer> results = sum.join();

        System.out.println("ordered = " + results);
        System.out.println("total = " +
                results.stream().mapToInt(Integer::intValue)
                        .sum());
    }
}
```

```bash
javac AllOfPractice.java
java AllOfPractice
```

```text
ordered = [16, 4, 9]
total = 29
```

Here completion order is **third → first → second**, while output order is **first → second → third**. For Exercise 2's solution see `AllOfSequenceDemo`; Exercise 3 see `AllOfOutcomesDemo`; Exercise 4 see `AllOfTimeoutDemo`; Exercise 5 see `AllOfBatchingDemo`. For Exercise 6, use `c = a.thenCompose(...)`, then `CompletableFuture.allOf(b, c).thenApply(...)` or `b.thenCombine(c, ...)` to combine the two succeeded branches.

## 21. Pre-Production Checklist

- Do I actually need to **wait for all**, or do I need the **first** result or two-stage composition?
- Have the futures been created/started properly before calling `allOf`?
- Do I remember `allOf` returns `CompletableFuture<Void>`, not a list?
- If `List<T>` is needed, did I use `thenApply` after the barrier and preserve input order?
- For differently typed futures, did I create a typed DTO/record rather than manual casts?
- If a child future fails, is the **all-or-nothing** or **partial success** policy clearly defined?
- If all errors are needed, did I map each future via `handle` into a separate outcome?
- Could a child future complete successfully with `null`? Is that distinguished from failure?
- Could the input be empty or contain null futures? Is that tested?
- Am I aware `join`/`get` use different exception types? Is interruption handled properly?
- Is the deadline at the aggregate, task, I/O client, or all three? Are timeouts enforced at the right layer?
- Does real work need cancellation? Do I understand `CompletableFuture.cancel(true)` does not guarantee interruption?
- Is concurrent execution of N futures bounded / using a bounded executor to avoid overloading downstream?
- Have I avoided blocking threads in the same executor needed to run the awaited tasks?
- Are task identifiers/indices preserved to correlate results and errors rather than relying on anonymous positions?
- Do tests simulate completion and failure with manually controlled futures instead of sleep?
- Are post-Java-8 APIs like `Stream.toList`, `failedFuture`, and `orTimeout` documented as requiring the example's Java 17+ target?
- If callbacks in `thenApply`/`handle` are heavy or perform I/O, was an explicit executor considered?

## 22. Current Oracle Java Documentation

- Java SE 26 — `CompletableFuture`, `allOf`, `anyOf`, `join`, `get`, `orTimeout`, `cancel`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- Java SE 26 — `CompletionStage`, `thenApply`, `thenCombine`, `thenCompose`, `handle`, and `whenComplete`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html
- Java SE 26 — `Future`, `get`, timeouts, and interruption: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html
- Java SE 26 — `ExecutorService` and executor lifecycle management: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html
- Java SE 26 — `TimeUnit`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeUnit.html
- Java SE 26 — `Stream`/`toList`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html
- Java SE 26 — `CompletionException`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionException.html

**Conclusion:** `CompletableFuture.allOf` is a **barrier waiting for all futures**, not a function returning `List<T>`. To collect all values, combine `allOf(...).thenApply(...)` with `join()` on each future, or build a `sequence` helper. For partial success, use `handle` to convert each future into an outcome; for timeouts/cancellation, manage them at the appropriate layer and never silently assume tasks were stopped. With many tasks, bounding concurrency and preserving input order/IDs are just as important as the collection statement itself.
