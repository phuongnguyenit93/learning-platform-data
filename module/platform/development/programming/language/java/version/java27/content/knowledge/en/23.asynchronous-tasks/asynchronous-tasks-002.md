# thenApply, thenCompose, and Combining Independent Results

In Java 27, `CompletableFuture<T>` and `CompletionStage<T>` let you describe a **dependency graph of tasks** instead of writing chains of calls that block on `get()` or `join()` at every step. The three most important operations when organizing this graph are:

- **`thenApply`:** transforms the result of a normally completed task from `T` to `U`.
- **`thenCompose`:** uses the result of the previous task to **initiate a subsequent asynchronous task**, flattening it into a single stage of `U`.
- **`thenCombine`:** combines the results of **two independent tasks** once both have completed normally; for more tasks, `CompletableFuture.allOf` can be used and each result collected afterward.

This lesson belongs to the **Asynchronous Tasks** chapter in the **Java 27 and Related Knowledge** module. All APIs covered are official Java SE 27 features requiring no preview flags. It avoids outdated assumptions about a single thread for all tasks, `Async` always spawning a new thread, or `CompletableFuture.cancel` automatically interrupting running work.

**Key takeaway:** choose operators based on **data relationships** between tasks first, then choose executors and error policies. Two independent operations should not be forced sequential merely because source code is written top-to-bottom.

## 1. Learning objectives

After this lesson, learners can:

1. Read and declare `CompletableFuture<T>` / `CompletionStage<T>` with accurate types.
2. Use `thenApply` for synchronous value transformations from `T` to `U` without creating nested futures.
3. Use `thenCompose` for **stage-returning** transformations to flatten `CompletionStage<CompletionStage<U>>` into `CompletionStage<U>`.
4. Design pipelines distinguishing **A → B** from **A in parallel with B → combine**.
5. Use `thenCombine`, `thenAcceptBoth`, `runAfterBoth`, and `allOf` for their intended purposes.
6. Collect a list of `CompletableFuture<T>` into `CompletableFuture<List<T>>` without unchecked casts.
7. Distinguish non-Async, default Async, and Async with a custom `Executor`.
8. Handle exceptional completion, timeouts, cancellation, and thread blocking at proper boundaries.
9. Identify anti-patterns such as `thenApply(x -> loadAsync(x).join())` or forcing independent futures to wait sequentially.
10. Decide when to use `CompletableFuture` versus another abstraction such as structured concurrency.

## 2. What is CompletionStage, and what is CompletableFuture?

### 2.1. A stage represents a result that may complete later

`CompletionStage<T>` is an interface describing a stage of a computation that may complete in the future. It provides methods for chaining, combining, and handling errors.

`CompletableFuture<T>` implements both `CompletionStage<T>` and `Future<T>`. Beyond stage-chaining methods, it allows direct completion, retrieving results with `join()/get()`, checking status, and applying timeouts.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> completed =
        CompletableFuture.completedFuture(21);

CompletableFuture<Integer> doubled =
        completed.thenApply(value -> value * 2);

System.out.println(doubled.join()); // 42
~~~

`completedFuture(21)` creates a normally completed future. `thenApply` creates a **new future** representing the transformation; the source future still holds the value `21`.

### 2.2. A stage is not necessarily running on its own thread

A `CompletableFuture<T>` may:

- Already be complete when created, such as `completedFuture`.
- Complete later via a task executed by an executor.
- Be completed from a callback, event handler, or another thread.
- Complete abnormally (*exceptionally*) instead of producing a success value.

Simply holding a `CompletableFuture<T>` variable does not prove a thread is running. A future is **an object representing completion state and result**, not synonymous with a dedicated thread.

### 2.3. Creating tasks with supplyAsync and runAsync

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> name =
        CompletableFuture.supplyAsync(() -> "Java 27");

CompletableFuture<Void> action =
        CompletableFuture.runAsync(() -> System.out.println("Working"));
~~~

- `supplyAsync(Supplier<T>)` takes work returning a value of type `T`.
- `runAsync(Runnable)` takes work returning no value, so the future has type `Void`.
- Both calls **schedule execution** of the work; they do not block the caller to wait for the result before returning the future.
- Without an `Executor`, `CompletableFuture` typically uses `ForkJoinPool.commonPool()` per API policy, with a documented fallback when the pool does not meet minimum parallelism. In practice, do not assume every workload fits the common pool.

### 2.4. Dependency graph determines behavior

~~~mermaid
flowchart LR
    A[Stage A] --> B[thenApply: transform result]
    B --> C[thenCompose: dependent stage]
    C --> D[Final stage]
~~~

A dependent stage can run its success callback only when **the source stage completes normally** and the operator's specific condition is met.

If the source stage completes abnormally, normal success callbacks like `thenApply`, `thenCompose`, and `thenCombine` are skipped, and the dependent result completes abnormally per the `CompletionStage` contract.

## 3. thenApply: transforming a value, similar to map

### 3.1. Signature and output type

On `CompletionStage<T>`, the type signature idea of `thenApply` is:

~~~java
<U> CompletionStage<U> thenApply(Function<? super T, ? extends U> fn);
~~~

The function `fn` receives result `T` and **directly returns a value `U`**. The new stage has result type `U`.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> raw =
        CompletableFuture.completedFuture("  java 27  ");

CompletableFuture<String> normalized =
        raw.thenApply(String::strip)
           .thenApply(String::toUpperCase);

System.out.println(normalized.join()); // JAVA 27
~~~

This is a pure data-transformation pipeline; there is no need to call `join()` between steps.

### 3.2. No extra asynchronous task is required

Example:

~~~java
CompletableFuture<Integer> result =
        CompletableFuture.completedFuture("15")
                .thenApply(Integer::parseInt)
                .thenApply(value -> value + 5);
~~~

Both lambdas simply transform values. There is no inherent reason to dispatch them onto separate threads.

`thenApply` **makes no promise** about which thread runs the callback. In the `CompletableFuture` implementation, a non-Async action may run on the thread completing the source or another thread invoking completion. If the source is already complete, the callback may also run inside the call that attaches the stage.

Therefore, do not use `thenApply` as a guarantee that code will stay off a request thread, UI thread, or event loop. If the transformation is heavy, consider `thenApplyAsync` with an appropriate executor.

### 3.3. Transforming to a different type

~~~java
record User(int id, String name) {}

CompletableFuture<User> userFuture =
        CompletableFuture.completedFuture(new User(7, "Lan"));

CompletableFuture<String> greeting =
        userFuture.thenApply(user -> "Hello " + user.name());
~~~

Types at each step:

~~~text
CompletableFuture<User>
    -- thenApply(User -> String) -->
CompletableFuture<String>
~~~

The compiler tracks the types, so using `thenApply(User::id)` yields a target stage of `CompletableFuture<Integer>`.

### 3.4. Mistake: returning a future inside thenApply

Suppose this API exists:

~~~java
static CompletableFuture<String> loadProfileAsync(int userId) {
    return CompletableFuture.completedFuture("profile:" + userId);
}
~~~

Writing:

~~~java
CompletableFuture<Integer> idFuture =
        CompletableFuture.completedFuture(7);

CompletableFuture<CompletableFuture<String>> nested =
        idFuture.thenApply(id -> loadProfileAsync(id));
~~~

This produces a **nested future**. The outer stage succeeds as soon as the lambda returns the **inner future object**, even if the inner future is not yet complete.

The issue is not syntax validity: the code compiles. However, if the goal is a `CompletableFuture<String>` representing the **final result**, use `thenCompose`.

## 4. thenCompose: chaining dependent tasks, similar to flatMap

### 4.1. When A's result determines how B runs

Suppose you must fetch a `User` first to obtain `user.id()` before calling a permission service:

~~~java
static CompletableFuture<User> loadUserAsync(int id) {
    return CompletableFuture.completedFuture(new User(id, "Lan"));
}

static CompletableFuture<Boolean> canReadAsync(User user) {
    return CompletableFuture.completedFuture(user.id() > 0);
}
~~~

The second stage has a **data dependency** on the first stage:

~~~java
CompletableFuture<Boolean> canRead =
        loadUserAsync(7)
                .thenCompose(user -> canReadAsync(user));
~~~

The output type is flattened:

~~~text
CompletableFuture<User>
    -- thenCompose(User -> CompletionStage<Boolean>) -->
CompletableFuture<Boolean>
~~~

### 4.2. Signature of thenCompose

~~~java
<U> CompletionStage<U> thenCompose(
        Function<? super T, ? extends CompletionStage<U>> fn);
~~~

The lambda `fn` returns **a `CompletionStage<U>`** rather than a plain `U`. The stage returned by `thenCompose` completes with the outcome of the stage returned by the lambda.

Example:

~~~java
CompletableFuture<String> userSummary =
        loadUserAsync(7)
                .thenCompose(user ->
                        canReadAsync(user)
                                .thenApply(canRead ->
                                        user.name() + ": " + canRead));
~~~

Here `canReadAsync(user)` is invoked only after `loadUserAsync(7)` completes normally and produces `user`. This is a **proper sequential dependency**, not a mistake that ruins asynchrony.

### 4.3. Direct comparison with thenApply

| Characteristic | `thenApply` | `thenCompose` |
|---|---|---|
| Lambda returns | Value `U` | `CompletionStage<U>` |
| Meaning | Transform result | Chain a subsequent asynchronous task |
| Type if lambda returns a future | `CompletionStage<CompletionStage<U>>` | `CompletionStage<U>` |
| Analogy | `Optional.map` / `Stream.map` | `Optional.flatMap` / `Stream.flatMap` |
| When to use | Formatting, parsing, pure computation | Calling another async API using the previous result |
| Does the next task depend on previous data? | Not the defining criterion | Usually the primary reason to use it |

### 4.4. Do not use join to "flatten"

**Avoid:**

~~~java
CompletableFuture<Boolean> awkward =
        loadUserAsync(7).thenApply(user -> canReadAsync(user).join());
~~~

Calling `join()` inside the lambda can **block the thread executing the callback** to wait for another future. This defeats the purpose of expressing asynchronous relationships via stages; in a small-thread executor, it can also contribute to starvation or deadlock if the awaited work needs that same executor.

**Prefer:**

~~~java
CompletableFuture<Boolean> natural =
        loadUserAsync(7).thenCompose(user -> canReadAsync(user));
~~~

`thenCompose` does not need to block waiting for the inner future inside the lambda. It binds the completion of the returned stage to the new stage.

### 4.5. Avoid returning a "stage that will never complete"

According to `CompletionStage` documentation, the function passed to `thenCompose` must arrange for the returned stage to **eventually complete** if the pipeline is to make progress.

Example:

~~~java
CompletableFuture<String> never = new CompletableFuture<>();

CompletableFuture<String> dependent =
        CompletableFuture.completedFuture(1)
                .thenCompose(id -> never);
~~~

If no code ever calls `never.complete(...)` or completes it abnormally, `dependent` will also wait forever. `thenCompose` does not impose a deadline or synthesize a result for an incomplete stage.

## 5. Sequential vs. independent relationships: distinguish before choosing an API

### 5.1. Two different task flows

**Dependent A → B:**

~~~text
Find User ──> get user.id ──> load User permissions
~~~

B can start only after A supplies the required data. This is the classic use case for `thenCompose`.

**Independent A and B:**

~~~text
          ┌──> fetch price
Start ────┤
          └──> fetch stock

Both complete ──> assemble quote
~~~

If fetching price does not need the stock result and vice versa, you can initiate **both futures before combining results**. This is the classic use case for `thenCombine`.

### 5.2. Avoid turning independent work sequential

Suppose:

~~~java
static CompletableFuture<Integer> priceAsync() {
    return CompletableFuture.completedFuture(100);
}

static CompletableFuture<Integer> stockAsync() {
    return CompletableFuture.completedFuture(4);
}
~~~

Unnecessary pattern:

~~~java
CompletableFuture<String> sequential =
        priceAsync().thenCompose(price ->
                stockAsync().thenApply(stock ->
                        "Price=" + price + ", stock=" + stock));
~~~

This is syntactically valid, but `stockAsync()` is invoked only after `priceAsync()` completes normally. If both APIs actually perform independent I/O, this introduces an artificial dependency and increases total latency.

More suitable pattern:

~~~java
CompletableFuture<Integer> price = priceAsync();
CompletableFuture<Integer> stock = stockAsync();

CompletableFuture<String> combined =
        price.thenCombine(stock, (p, s) ->
                "Price=" + p + ", stock=" + s);
~~~

When `priceAsync`/`stockAsync` execute truly asynchronously, both tasks can progress concurrently. Even so, **actual parallelism** still depends on the executor, data sources, and available resources; writing `thenCombine` alone does not guarantee both tasks run simultaneously.

## 6. thenCombine: combining results of two independent stages

### 6.1. Signature and trigger condition

~~~java
<U, V> CompletionStage<V> thenCombine(
        CompletionStage<? extends U> other,
        BiFunction<? super T, ? super U, ? extends V> fn);
~~~

If the first stage yields `T` and the other yields `U`, the function combines both into `V`. The callback is invoked when **both** stages complete normally.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> unitPrice =
        CompletableFuture.completedFuture(120);

CompletableFuture<Integer> quantity =
        CompletableFuture.completedFuture(3);

CompletableFuture<Integer> total =
        unitPrice.thenCombine(quantity,
                (price, count) -> price * count);

System.out.println(total.join()); // 360
~~~

`thenCombine` does not by itself turn inputs into active running tasks: in the example above, both futures are already completed. For real asynchronous work, you must start two separate async calls or use `supplyAsync`/appropriate libraries.

### 6.2. When one branch fails

If either stage fails to complete normally, `thenCombine`'s `BiFunction` is not run, and the dependent stage completes abnormally per the `CompletionStage` rules.

Do not assume exceptions from both branches are aggregated completely. If both fail, the combined stage has no contract to "return a list of both causes"; the winning exception order/source can vary with completion timing. If you must record **every** independent failure, model each branch's outcome explicitly before combining.

### 6.3. thenCombine does not pick a scheduler automatically

Variant:

~~~java
CompletableFuture<String> result =
        price.thenCombine(stock,
                (p, s) -> "Price=" + p + ", stock=" + s);
~~~

Without the `Async` suffix, the combining callback may run on the thread completing either stage or a thread involved in completion. You cannot rely on the completion order of A/B to predict which exact thread runs the callback.

If combining is CPU-heavy or must run on a specific executor, use `thenCombineAsync(other, fn, executor)`.

### 6.4. thenAcceptBoth and runAfterBoth

When you **do not need a return value** but must wait for both stages:

~~~java
CompletableFuture<Void> report =
        unitPrice.thenAcceptBoth(quantity, (p, q) ->
                System.out.println("Total = " + (p * q)));
~~~

`thenAcceptBoth` receives both results, performs a side effect, and returns `CompletableFuture<Void>`.

~~~java
CompletableFuture<Void> markFinished =
        unitPrice.runAfterBoth(quantity,
                () -> System.out.println("Both done"));
~~~

`runAfterBoth` only waits for both to complete normally and runs a `Runnable`, **without passing values** from either stage to the callback.

| Method | Needs data from both stages? | Returns |
|---|---|---|
| `thenCombine` | Yes | Stage of new value `V` |
| `thenAcceptBoth` | Yes | `Void` stage |
| `runAfterBoth` | No | `Void` stage |

## 7. Decision diagram for thenApply, thenCompose, thenCombine

~~~mermaid
flowchart TD
    Start[Have one or more CompletionStages] --> Q1{What does the next step need?}
    Q1 -->|Transform T to U| Apply[thenApply]
    Q1 -->|From T, call API returning stage U| Compose[thenCompose]
    Q1 -->|Combine two independent results| Combine[thenCombine]
    Q1 -->|Wait for N futures| All[CompletableFuture.allOf]
    Apply --> Observe[Observe completion or return stage]
    Compose --> Observe
    Combine --> Observe
    All --> Collect[Collect individual results after allOf]
    Collect --> Observe
~~~

**Dependency check question:** "If I ignore A's result, can I start B right now?"

- If **no**, B depends on A: `thenCompose` is usually right when B returns a stage.
- If **yes**, B is independent of A: create both first and combine via `thenCombine` or `allOf`.
- If the next step merely computes a value from A with no further async call: `thenApply`.

## 8. allOf: coordinating multiple independent results

### 8.1. allOf waits on multiple CompletableFutures

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> a = CompletableFuture.completedFuture(10);
CompletableFuture<Integer> b = CompletableFuture.completedFuture(20);
CompletableFuture<Integer> c = CompletableFuture.completedFuture(30);

CompletableFuture<Void> all =
        CompletableFuture.allOf(a, b, c);

all.join();
System.out.println(a.join() + b.join() + c.join()); // 60
~~~

`allOf` returns `CompletableFuture<Void>`. It completes when **all** passed futures complete; if any completes abnormally, `allOf` also completes abnormally. Individual branch values are not gathered into the `Void` result.

If the input array is empty, `allOf()` returns a normally completed future with value `null`.

### 8.2. allOf does not mean parallel execution

~~~java
CompletableFuture<Void> done =
        CompletableFuture.allOf(taskA, taskB, taskC);
~~~

This statement only **registers an aggregate completion condition**. It does not schedule `taskA`/`taskB`/`taskC` if they have not been scheduled; it creates no new threads; it does not guarantee the underlying task sources can make progress.

Tasks must be created/started beforehand:

~~~java
CompletableFuture<Integer> left =
        CompletableFuture.supplyAsync(() -> 10);

CompletableFuture<Integer> right =
        CompletableFuture.supplyAsync(() -> 20);

CompletableFuture<Integer> sum =
        left.thenCombine(right, Integer::sum);
~~~

In this example `left` and `right` are scheduled independently before being combined. While both may run concurrently, actual concurrency depends on the executor and environment.

### 8.3. Collecting a list of same-typed futures

A useful utility takes `List<CompletableFuture<T>>` and returns `CompletableFuture<List<T>>`:

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;

static <T> CompletableFuture<List<T>> sequence(
        List<CompletableFuture<T>> futures) {

    CompletableFuture<?>[] array =
            futures.toArray(CompletableFuture<?>[]::new);

    return CompletableFuture.allOf(array)
            .thenApply(ignored ->
                    futures.stream()
                            .map(CompletableFuture::join)
                            .toList());
}
~~~

**Why is `join` acceptable here?** `thenApply` runs only after `allOf(array)` completes **normally**, at which point every input future has also completed normally. Those `join()` calls merely read already-available results rather than blocking to wait for newly started tasks.

Unlike `thenApply(x -> doAsync(x).join())` in section 4, this utility does not block waiting on an in-flight stage.

~~~java
List<CompletableFuture<Integer>> items = List.of(
        CompletableFuture.completedFuture(3),
        CompletableFuture.completedFuture(7),
        CompletableFuture.completedFuture(11)
);

CompletableFuture<List<Integer>> values = sequence(items);

System.out.println(values.join()); // [3, 7, 11]
~~~

Results are collected in **the order of the input list**, not in the order each future completed.

### 8.4. Do not gather everything if the task set is huge

Even with `allOf`, launching tens of thousands of concurrent I/O tasks can cause:

- Overload on APIs, database connection pools, or file descriptors.
- Holding many result objects on the heap before aggregation.
- Increased contention and latency under rate limits.
- Difficulty controlling failure/cancellation and retries.

For large task counts, bound concurrency with executors, semaphores, batching, streaming, or an abstraction with backpressure. `allOf` is a completion combinator, **not a concurrency limiter**.

### 8.5. CompletableFuture vs. CompletionStage regarding allOf

`thenApply`, `thenCompose`, and `thenCombine` are methods on `CompletionStage`; `allOf` is a **static method on `CompletableFuture`**.

If you hold a generic `CompletionStage<T>`, you cannot call `CompletionStage.allOf(...)`. You can consider `stage.toCompletableFuture()` when `allOf` is needed, provided conversion aligns with the implementation's contract; do not cast arbitrarily to `CompletableFuture`.

## 9. How allOf, anyOf, and applyToEither differ

### 9.1. Wait for all or wait for one?

| Tool | When does it complete? | Result shape | Notes |
|---|---|---|---|
| `thenCombine` | Both stages complete normally to run combiner | `V` | Preserves both branch types |
| `CompletableFuture.allOf` | All futures complete | `Void` | Does not gather values automatically |
| `CompletableFuture.anyOf` | One future completes, normally or abnormally | `Object` | Wide return type; may complete exceptionally |
| `applyToEither` | Either stage completes normally to run function | `U` | Useful for matching result types |
| `acceptEither` | Either stage completes normally to run action | `Void` | Produces no new value |

### 9.2. anyOf is not "wait for the first successful element" in all cases

~~~java
CompletableFuture<Integer> first = CompletableFuture.completedFuture(1);
CompletableFuture<Integer> second = CompletableFuture.completedFuture(2);

CompletableFuture<Object> any =
        CompletableFuture.anyOf(first, second);
~~~

`anyOf` completes with the result **or error** of whichever future finishes first in the race. If one future fails first, the composite future can fail even if remaining futures would succeed later.

Additionally, `anyOf` returns `CompletableFuture<Object>` because input futures can have different types. Do not use unchecked casts assuming the result is definitely of type `T`.

### 9.3. applyToEither uses a normally completed result

~~~java
CompletableFuture<String> primary =
        CompletableFuture.completedFuture("primary");

CompletableFuture<String> backup =
        CompletableFuture.completedFuture("backup");

CompletableFuture<String> chosen =
        primary.applyToEither(backup, String::toUpperCase);
~~~

`applyToEither` runs the function with the result of whichever of the two stages completes normally; it guarantees no fixed priority rule if both are already ready. Failure behavior when branches complete abnormally must be read from the specification rather than assuming this is a complete "retry/failover" mechanism.

If the goal is fallback upon error, `exceptionallyCompose` or a controlled recovery policy usually expresses intent more clearly than `anyOf`/`applyToEither`.

## 10. What does Async mean? Choosing an Executor

### 10.1. Key variants

For an operator like `thenApply`, there are typically three forms:

~~~java
stage.thenApply(fn);
stage.thenApplyAsync(fn);
stage.thenApplyAsync(fn, executor);
~~~

The same applies to `thenComposeAsync` and `thenCombineAsync`.

- **Non-Async:** does not request scheduling the callback on a separate async executor; the callback may run on the completing thread or a thread participating in completion.
- **Async without executor:** uses the stage's default asynchronous execution facility. For a regular `CompletableFuture`, this is typically `ForkJoinPool.commonPool()`.
- **Async with executor:** schedules the callback to run via the supplied `Executor`; the caller is responsible for choosing, managing the lifecycle of, and bounding that executor's resources.

`thenApplyAsync` **does not promise to create a new thread** and does not turn a computation into non-blocking I/O. It only affects **how callback execution is scheduled**.

### 10.2. Short, non-blocking callbacks rarely need Async

~~~java
CompletableFuture<String> label =
        userFuture.thenApply(user -> user.name().toUpperCase());
~~~

This is a short transformation with no I/O, generally well-suited to `thenApply`.

If the callback performs a heavy CPU-bound transformation, consider a dedicated executor:

~~~java
CompletableFuture<Result> analyzed =
        inputFuture.thenApplyAsync(
                input -> analyzeCpuIntensive(input), cpuExecutor);
~~~

This snippet is structural: `Result`, `inputFuture`, `analyzeCpuIntensive`, and `cpuExecutor` are defined in the real application. The executor must be configured to match workload characteristics.

### 10.3. Example with virtual-thread-per-task executor

Java 27 has stable virtual threads support. For tasks involving **traditional blocking I/O** calls, you can supply an executor that creates a virtual thread per task:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    CompletableFuture<String> a =
            CompletableFuture.supplyAsync(() -> "A", executor);
    CompletableFuture<String> b =
            CompletableFuture.supplyAsync(() -> "B", executor);

    String together = a.thenCombine(b, (x, y) -> x + y).join();
    System.out.println(together);
}
~~~

`ExecutorService` is closed by `try`-with-resources; `close()` waits for submitted tasks to finish per contract. For long-lived applications, manage executor lifecycles at service boundaries rather than creating a new executor per request without a shutdown policy.

Virtual threads reduce the overhead of many I/O-waiting tasks in appropriate scenarios, but **they do not add CPU cores** and do not remove the need to bound database connections, rate limits, or memory. `thenApplyAsync` does not automatically run on a virtual thread unless the chosen executor actually uses virtual threads.

### 10.4. Never block the executor inside a callback

Example to avoid:

~~~java
CompletableFuture<Integer> risk =
        futureA.thenApply(value ->
                futureB.join() + value);
~~~

If `futureB` is not yet complete, the thread executing the callback may block. If dependent tasks share the same thread-limited executor, the code can cause starvation or deadlock.

If A and B are independent, prefer:

~~~java
CompletableFuture<Integer> better =
        futureA.thenCombine(futureB, Integer::sum);
~~~

If B genuinely must be created from A, use `thenCompose`, not `join`, to link the stages.

## 11. Exceptional completion and where to handle errors

### 11.1. A pipeline can complete abnormally

~~~java
CompletableFuture<Integer> parsed =
        CompletableFuture.completedFuture("not-a-number")
                .thenApply(Integer::parseInt);
~~~

The `Integer.parseInt` callback throws `NumberFormatException`; the dependent stage completes exceptionally. Subsequent success steps do not execute normally.

This is not a situation where `thenApply` returns a special error value; a stage has **two outcome channels**: normal completion or abnormal completion.

### 11.2. exceptionally: convert an error into a fallback value

~~~java
CompletableFuture<Integer> safe =
        CompletableFuture.completedFuture("not-a-number")
                .thenApply(Integer::parseInt)
                .exceptionally(error -> 0);

System.out.println(safe.join()); // 0
~~~

`exceptionally` runs when upstream completes abnormally and returns a replacement success value.

Use a fallback of `0` only if **0 is a meaningful value** under the contract. If a parse failure must be reported to the caller, do not mask the error with an arbitrary default number.

### 11.3. handle: transform both success and error

~~~java
record Outcome<T>(T value, Throwable error) {
    boolean succeeded() {
        return error == null;
    }
}

CompletableFuture<Outcome<Integer>> observed =
        parsed.handle((value, error) -> new Outcome<>(value, error));
~~~

`handle` receives both value and exception (one of which may be `null`). Use it when you need to model each branch's outcome for combination or error reporting instead of letting the exception propagate directly.

Note: a successful completion **can also carry a `null` value**; if `null` is used, failure detection must rely on the `error` parameter, not just `value`.

### 11.4. whenComplete: observe, not primarily for recovery

~~~java
CompletableFuture<Integer> tracked =
        parsed.whenComplete((value, error) -> {
            if (error != null) {
                System.err.println("Parse failed: " + error);
            }
        });
~~~

`whenComplete` is suited for metrics/log observation upon completion. It is designed to forward the original result or exception; unlike `handle`, the callback does not return a replacement value.

If a `whenComplete` callback throws an exception itself, the dependent stage's outcome may change per API rules. Keep side effects short, reliable, and free of unnecessary new errors.

### 11.5. exceptionallyCompose: fallback is also an async task

When error recovery requires calling a fallback API that **returns a future**:

~~~java
static CompletableFuture<String> fromPrimary() {
    return CompletableFuture.failedFuture(
            new IllegalStateException("Primary unavailable"));
}

static CompletableFuture<String> fromBackup() {
    return CompletableFuture.completedFuture("backup-value");
}

CompletableFuture<String> recovered =
        fromPrimary().exceptionallyCompose(error -> fromBackup());
~~~

`exceptionallyCompose` flattens the recovery stage just as `thenCompose` flattens a success stage. It is preferable to `exceptionally(error -> fromBackup().join())` because it avoids blocking to wait on the fallback.

### 11.6. Handle errors per branch or after combining?

**Per-branch fallback before combining:**

~~~java
CompletableFuture<Integer> safePrice =
        priceFuture.exceptionally(error -> 0);

CompletableFuture<Integer> safeStock =
        stockFuture.exceptionally(error -> 0);

CompletableFuture<String> result =
        safePrice.thenCombine(safeStock,
                (p, s) -> "price=" + p + ", stock=" + s);
~~~

This allows the pipeline to combine results when each failure has a valid fallback policy. However, if `0` could be mistaken for a real price or real zero inventory, this is unsafe for business logic. Use typed outcomes or explicit failure notices instead.

**Catching after combining:**

~~~java
CompletableFuture<String> resultOrError =
        priceFuture.thenCombine(stockFuture,
                (p, s) -> "price=" + p + ", stock=" + s)
        .exceptionally(error -> "Not available");
~~~

This can be simple if any failure leads to a single shared failure response. It does not guarantee both failing branches are reported individually in full.

## 12. join, get, and completion state

### 12.1. join() to obtain results at a boundary

~~~java
CompletableFuture<String> future =
        CompletableFuture.completedFuture("done");

String result = future.join();
~~~

`join()` waits if the future is not yet complete. On exceptional completion, it may throw `CompletionException`, or `CancellationException` if the future was cancelled.

Because `join` is a blocking operation at boundaries, avoid calling it inside callbacks running on busy executors or event loops, unless completion is already guaranteed (such as after `allOf` completes normally).

### 12.2. get() is the Future API with checked exceptions

~~~java
try {
    String result = future.get();
    System.out.println(result);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} catch (java.util.concurrent.ExecutionException e) {
    System.err.println("Task failed: " + e.getCause());
}
~~~

`get()` can throw checked `InterruptedException` / `ExecutionException`; `join()` uses unchecked exceptions on the failure path. `get(timeout, unit)` can also throw `TimeoutException`.

Choose the API based on the integration boundary. Within stage pipelines, prefer structuring with `thenApply`, `thenCompose`, and `thenCombine` rather than repeated `get` calls.

### 12.3. Errors must still be preserved and reported accurately

An error from a computation may be wrapped in `CompletionException` or `ExecutionException`. Do not call `error.getMessage()` and discard the cause in observability systems.

When normalizing errors for an API, preserve the chain and distinguish failures caused by invalid input, timeouts, cancellation, connection errors, or programming bugs. `CompletableFuture` is a completion-propagation mechanism, not a substitute for business error contract design.

## 13. Timeouts and cancellation: what is actually bounded?

### 13.1. orTimeout mutates the outcome of the CompletableFuture itself

~~~java
import java.util.concurrent.TimeUnit;

CompletableFuture<String> timed =
        externalCall.orTimeout(2, TimeUnit.SECONDS);
~~~

`orTimeout` causes **the target future itself** to complete exceptionally with `TimeoutException` if it is not done within the given time. Per the API documentation, it returns **`this`**, not a new dependent future.

Therefore, if `externalCall` is shared by multiple callers, placing a timeout directly on it can affect other dependents. Pipeline design should clarify which future owns completion mutation and where deadlines are placed.

### 13.2. completeOnTimeout supplies a default value

~~~java
CompletableFuture<String> withDefault =
        externalCall.completeOnTimeout("not-available",
                2, TimeUnit.SECONDS);
~~~

`completeOnTimeout` also returns **the target future itself**, but completes normally with the fallback value if not finished before the deadline.

Use it only when a default makes clear semantic sense. A `not-available` response does not prove that the backend request has stopped.

### 13.3. Timeouts do not automatically cancel underlying computation

Timeouts/cancellations at the `CompletableFuture` layer generally only alter the future's **completion state**. They do not necessarily stop an HTTP call, database query, or task already started by an executor.

In particular, in the `CompletableFuture` implementation, the `mayInterruptIfRunning` parameter of `cancel(...)` **is not used to control processing via interruption** under the current contract.

To control real resources, configure timeouts/cancellation in the I/O API itself, limit task counts, close resources, and propagate cancellation signals down to the work-executing layer.

### 13.4. Failure in one branch does not cancel sibling branches

When `thenCombine` or `allOf` completes exceptionally, source tasks are not automatically cancelled or rolled back. Another branch may continue running and produce side effects.

If the system requires **fail-fast behavior and cancellation of remaining tasks**, design this policy explicitly or choose an abstraction that manages task-group lifetimes. Do not infer from a failed aggregate future that all underlying work has stopped.

## 14. Complete Java example: dependent + independent

Save the following code as `AsyncCompositionDemo.java`. The example uses immutable records and an `ExecutorService` creating a virtual thread per task (stable in Java 27). No database, HTTP server, or external library is required.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class AsyncCompositionDemo {

    record User(int id, String name) {}
    record Permission(boolean canViewPrice) {}
    record Price(String sku, int amount) {}
    record Stock(String sku, int quantity) {}
    record Offer(String sku, int amount, int quantity) {}

    static CompletableFuture<User> findUserAsync(
            int userId, Executor executor) {

        return CompletableFuture.supplyAsync(
                () -> new User(userId, "Lan"), executor);
    }

    static CompletableFuture<Permission> loadPermissionAsync(
            int userId, Executor executor) {

        return CompletableFuture.supplyAsync(
                () -> new Permission(userId > 0), executor);
    }

    static CompletableFuture<Price> loadPriceAsync(
            String sku, Executor executor) {

        return CompletableFuture.supplyAsync(
                () -> new Price(sku, 125_000), executor);
    }

    static CompletableFuture<Stock> loadStockAsync(
            String sku, Executor executor) {

        return CompletableFuture.supplyAsync(
                () -> new Stock(sku, 8), executor);
    }

    public static void main(String[] args) {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            // Dependent branch: needs User first before checking access permission.
            CompletableFuture<User> userFuture =
                    findUserAsync(7, executor);

            CompletableFuture<Permission> permissionFuture =
                    userFuture.thenCompose(user ->
                            loadPermissionAsync(user.id(), executor));

            // Synchronous transformation branch from User to String.
            CompletableFuture<String> greetingFuture =
                    userFuture.thenApply(user ->
                            "Hello " + user.name());

            // Two independent tasks: start both before combining.
            CompletableFuture<Price> priceFuture =
                    loadPriceAsync("SKU-01", executor);

            CompletableFuture<Stock> stockFuture =
                    loadStockAsync("SKU-01", executor);

            CompletableFuture<Offer> offerFuture =
                    priceFuture.thenCombine(stockFuture,
                            (price, stock) -> new Offer(
                                    price.sku(),
                                    price.amount(),
                                    stock.quantity()));

            // Once both permission and offer are ready, build display text.
            CompletableFuture<String> reportFuture =
                    permissionFuture.thenCombine(offerFuture,
                            (permission, offer) -> {
                                if (!permission.canViewPrice()) {
                                    return "Not permitted to view price";
                                }

                                return "SKU=" + offer.sku()
                                        + ", price=" + offer.amount()
                                        + ", stock=" + offer.quantity();
                            });

            // Wait for both output branches before reading in main().
            CompletableFuture.allOf(greetingFuture, reportFuture).join();

            System.out.println(greetingFuture.join());
            System.out.println(reportFuture.join());
        }
    }
}
~~~

Compile and run:

~~~bash
javac AsyncCompositionDemo.java
java AsyncCompositionDemo
~~~

The output includes the greeting and the report for `SKU-01` at price `125000`, quantity `8`. **Internal execution order of suppliers is not fixed**, but the print statements after `allOf(...).join()` execute in the order specified by `main`.

### 14.1. Reading the example's task graph

~~~mermaid
flowchart LR
    U[findUserAsync] --> G[thenApply: greeting]
    U --> C[thenCompose: loadPermissionAsync]
    P[loadPriceAsync] --> O[thenCombine: Offer]
    S[loadStockAsync] --> O
    C --> R[thenCombine: report]
    O --> R
    G --> A[allOf]
    R --> A
~~~

Relationships to note:

- `loadPermissionAsync` **depends** on `User`, so it is called inside `thenCompose`.
- `greetingFuture` merely transforms `User` to `String`, so it uses `thenApply`.
- `loadPriceAsync` and `loadStockAsync` do not need each other's results, so they start separately and join via `thenCombine`.
- `reportFuture` depends on **both** permission and offer.
- `allOf` is used only to wait on the two final branches; reading values via `join` occurs after both complete normally.

### 14.2. Some production considerations

The demo uses fixed values and does not represent real network or DB operations. In real applications:

- Real I/O API calls require deadlines, connection pool protection, and concurrency limits.
- Never retain sensitive data in exception messages/logs.
- Access permissions must be enforced **before exposing data** at every boundary, not merely by hiding a string at the rendering layer.
- Failures on any required branch must map to an appropriate outcome, never defaulting silently to success.
- Executor lifecycles must be managed at the service scope; closing the executor upon leaving `try` makes sense for a console application.

## 15. Common misconceptions and mistakes

| Misconception/mistake | Consequence | Proper practice |
|---|---|---|
| `thenApply` and `thenCompose` are equivalent | Creates nested futures or type errors | `thenApply` takes `T -> U`; `thenCompose` takes `T -> Stage<U>` |
| `thenApply(x -> async(x).join())` is good async style | Blocks callback threads, risks starvation | Use `thenCompose(x -> async(x))` |
| Writing two independent operations in one `thenCompose` chain | Accidentally serializes workload | Start both first, use `thenCombine` |
| `thenCombine` starts both tasks automatically | Misunderstanding of scheduling | Source tasks must already be created/scheduled |
| `thenApplyAsync` always spawns a new thread | Misunderstanding of executors | Choose a suitable `Executor` and measure workload |
| No `Async` suffix means callback runs on caller thread | No thread affinity guarantee | Never rely on specific threads; pass an executor if needed |
| `allOf` returns a `List<T>` | Returns only `CompletableFuture<Void>` | Collect typed results separately after `allOf` succeeds |
| `anyOf` always waits for a success | A failing future can also decide outcome | Distinguish racing from recovery |
| `allOf` automatically cancels siblings when one fails | Remaining branches may keep running | Design separate cancellation/cleanup |
| `thenCombine` aggregates all exceptions from both branches | Missing per-branch failure details | Use `handle`/outcomes per branch if needed |
| `exceptionally(error -> 0)` is always safe | Hides business failures behind `0` | Fallbacks must have valid domain semantics |
| `whenComplete` is meant to alter values | Not its purpose | Use `handle`/`exceptionally` to transform outcomes |
| `orTimeout` creates a new stage | It returns the target future itself | Watch out for shared futures and mutation |
| `cancel(true)` definitely interrupts CF work | API does not use that flag to control interruption | Cancellation needs mechanisms at the actual execution layer |
| `join` is always non-blocking | It can wait until the future completes | Call `join` only at proper boundaries or after normal `allOf` |
| Using `commonPool` for all blocking I/O | Resource contention | Choose suitable executors, concurrency limits, and timeouts |
| Using virtual threads means no backpressure needed | Can overload backends/heap | Bound task counts and external resources |

## 16. CompletableFuture pipeline design checklist

Before finalizing an asynchronous pipeline:

1. **Draw the dependency graph.** Which steps need prior values? Which are independent?
2. **Pick the right combinator.** Value transformation uses `thenApply`; stage-returning API calls use `thenCompose`; combining two independent branches uses `thenCombine`.
3. **Start independent branches early.** Do not put an independent task inside a dependent lambda if it needs no upstream result.
4. **Preserve types.** Avoid nested futures and unchecked casts with `allOf`/`anyOf`.
5. **Specify executors.** CPU-bound and blocking I/O have different characteristics; never assume the common pool suits everything.
6. **Avoid blocking in callbacks.** Do not call `join`/`get` to unwrap an in-flight future when stage operators apply.
7. **Choose where to handle errors.** Per-branch fallback or pipeline-wide failure? Must causes be preserved?
8. **Define deadlines.** Future timeouts and real I/O timeouts are distinct concepts.
9. **Manage cancellation.** A failed or cancelled aggregate future does not guarantee source tasks have stopped.
10. **Bound concurrency.** A huge list of futures is not throttled by `allOf`.
11. **Manage executor lifecycle.** Create/close intentionally; avoid submitting to shut-down resources.
12. **Test thoroughly.** Success, single-branch failure, multi-branch failure, timeout, empty input, cancellation, `null` result, and out-of-order completions.
13. **Observe the system.** Track latency, per-dependency errors, queueing, and executor saturation.
14. **Prefer built-for-purpose APIs.** If task lifetimes must be managed as a group with collective cancellation, consider abstractions designed for task groups instead of patching together `allOf`.

## 17. Self-check questions

1. How does `thenApply` differ from `thenCompose` in terms of the lambda's return type?
2. If `fetchUserAsync` returns `CompletableFuture<User>`, why can `thenApply(user -> fetchPermissionsAsync(user))` produce a nested future?
3. When does `thenCompose` help avoid a potentially thread-blocking `join()`?
4. Should two HTTP requests that do not use each other's results be started before or after chaining `thenCombine`?
5. How does `thenCombine` differ from `thenAcceptBoth` and `runAfterBoth` in data and return type?
6. What return type does `CompletableFuture.allOf` have? How do you retrieve `List<T>`?
7. Why can calling `join` inside `thenApply` after `allOf` succeeds be reasonable?
8. When one branch of `thenCombine` completes exceptionally, is the combining lambda invoked?
9. What scheduling mechanism does `thenApplyAsync` without an `Executor` use on a regular `CompletableFuture`?
10. Is a non-Async callback guaranteed to run on the thread that called `thenApply`?
11. When should you use `exceptionally`, `handle`, `whenComplete`, and `exceptionallyCompose`?
12. Does `allOf` completing exceptionally mean all child tasks have been cancelled or rolled back?
13. Does `anyOf` guarantee returning the first success and type `T` across inputs of different types?
14. Does `orTimeout` return a new dependent future or mutate the target future?
15. Why is a future-level timeout insufficient to guarantee that an HTTP request or database query actually stopped?
16. When is a virtual-thread-per-task executor appropriate, and why must backend connections still be bounded?
17. Why can an executor with very few workers combined with `join` inside callbacks suffer starvation?
18. In `AsyncCompositionDemo`, why did permission use `thenCompose` while offer used `thenCombine`?

## 18. Official documentation for Java SE 27

- [Java SE 27 API — CompletionStage](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionStage.html): signatures and semantics of `thenApply`, `thenCompose`, `thenCombine`, `applyToEither`, `handle`, and `whenComplete`.
- [Java SE 27 API — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `supplyAsync`, `allOf`, `anyOf`, `join`, `get`, `orTimeout`, `completeOnTimeout`, `cancel`, and executor selection.
- [Java SE 27 API — Executor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executor.html): task-scheduling contract replacing the assumption of a new thread per action.
- [Java SE 27 API — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): executor lifecycle, `close`, and task management.
- [Java SE 27 API — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor` and other executor factories.
- [Java SE 27 API — CompletionException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionException.html): cause wrapper on abnormal completion.
- [Java SE 27 API — ExecutionException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutionException.html): exception when using `get`.
- [Java SE 27 API — TimeUnit](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/TimeUnit.html): timeout units.
