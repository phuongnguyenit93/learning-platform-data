# CompletionStage and the Dependent Task Model in Java

## 1. Goal: Expressing a Workflow as a Dependency Graph

In an application, an operation is often not **one** function that runs and finishes. For example, to build a profile page, the system needs to:

1. Load user information by ID.
2. Once the user is known, **concurrently** load the detailed profile and UI preferences.
3. Prepare a greeting based on the name, independent of the profile-loading branch.
4. Combine them into the result page only when the required data is ready.
5. If a branch fails, decide whether to return the error, recover with a fallback value, or run an asynchronous alternative operation.

`java.util.concurrent.CompletionStage<T>` is a Java interface that describes **a stage of work that may complete in the future** and the **subsequent stages that depend on the result or completion state of the preceding stage**. Methods such as `thenApply`, `thenCompose`, and `thenCombine` create **new stages** and connect them into a **dependency graph**. This API was introduced in Java 8 and remains the core model used in modern Java.

`CompletableFuture<T>` is the most common implementation of `CompletionStage<T>`. It also implements `Future<T>`, providing ways to create, complete, monitor, await, and cancel a task. It is important to distinguish the **dependency contract** of `CompletionStage` from the **completion management capabilities** of `CompletableFuture`.

This article clarifies:

- What **stage**, **dependency**, **fan-out**, **fan-in**, and **composition** mean, and why the typical model is a directed acyclic graph (DAG).
- Distinguishing sequential dependent processing (`thenApply`, `thenCompose`) from coordinating multiple branches (`thenCombine`, `allOf`, `anyOf`, `applyToEither`).
- How callbacks are triggered and **who can execute a callback**, including `Async` variants and explicit `Executor`s.
- Propagation of normal completion, errors, and cancellation; recovery options `exceptionally`, `handle`, `whenComplete`, `exceptionallyCompose`.
- How to organize a testable asynchronous workflow with timeouts and resources that have a clear lifecycle.
- **Compilable and runnable** Java 17+ examples with deterministic stdout for easy verification.

This article only uses APIs that are still supported; modern methods such as `exceptionallyCompose` (Java 12+) and `orTimeout` (Java 9+) will be distinguished from the original Java 8 APIs rather than assuming every method existed in the first release.

## 2. What Is CompletionStage? What Does CompletableFuture Add?

### 2.1. A stage has three completion states to distinguish

A `CompletionStage<T>` represents a **future result of type `T`**:

- **Pending:** the result/exception is not yet determined; the stage has not completed.
- **Normal completion:** has a result of type `T`, **which may be `null`** if the stage's contract allows it.
- **Exceptional completion:** has an error, including errors thrown inside a dependent handler function. For `CompletableFuture`, **cancel** is treated as a form of exceptional completion.

A new stage created by `thenApply` is not an operation that blocks the calling thread to wait for a result. It describes **what to do after the upstream completes normally**. If the upstream has already completed, the callback can run very early, even immediately upon attachment.

`CompletionStage` itself **does not have** `get()`, `join()`, `complete()`, `cancel()`, or factory methods like `supplyAsync`. Those belong to `CompletableFuture` or related types.

### 2.2. Roles of the interface and implementation

| Concept | `CompletionStage<T>` | `CompletableFuture<T>` |
| --- | --- | --- |
| Role | Contract for coordinating stages | Concrete implementation of stage and Future |
| Creation | No `supplyAsync` factory on the interface | `supplyAsync`, `runAsync`, constructor, `completedFuture` |
| Attaching continuations | `thenApply`, `thenCompose`, `thenCombine`… | Has all of them and returns CompletableFuture per the implementation |
| Active completion | Not defined | `complete`, `completeExceptionally` |
| Awaiting result | No direct `get`/`join` | `get`, `join` |
| Cancellation | No direct `cancel` | `cancel` per CompletableFuture policy |
| Timeout | Does not define `orTimeout` | `orTimeout`, `completeOnTimeout` |
| Interoperability | `toCompletableFuture()` | `toCompletableFuture()` may return the instance itself |

**API design principle:** A service can return `CompletionStage<Result>` so callers can **compose further work** without necessarily being granted the authority to decide manual completion. If you return `CompletableFuture` directly, callers can see `complete`, `cancel`, and other state-controlling operations.

`CompletionStage` is not “a way to run a thread,” and an interface itself cannot **start** a task. A stage may already be completed, or it may be completed by a network callback, timer, queue, or a task on an executor. **Having a dependency graph alone** does not guarantee the entire system is non-blocking if the callbacks inside still perform blocking I/O.

### 2.3. Creating the first stage

Common factories on `CompletableFuture`:

```java
CompletionStage<Integer> alreadyDone =
        CompletableFuture.completedFuture(10);

CompletionStage<Integer> background =
        CompletableFuture.supplyAsync(() -> 10, executor);

CompletionStage<Void> sideEffect =
        CompletableFuture.runAsync(() -> doWork(), executor);
```

This is an **illustrative snippet**; it requires `Executor executor` and `doWork()` to be declared in context. `completedFuture` creates an already completed stage; `supplyAsync` runs a `Supplier<T>` on an executor, completing with a value or an exception; `runAsync` runs a `Runnable` and completes with a result of type `Void`.

You can create a promise waiting for an external event:

```java
CompletableFuture<String> promise = new CompletableFuture<>();
CompletionStage<Integer> length = promise.thenApply(String::length);

// Elsewhere, under the promise's ownership:
promise.complete("Java");
```

After `complete("Java")`, the `length` stage has result 4. **Creating a promise does not automatically start work**; the producer of the result is responsible for completing it in due time.

## 3. Reading a Dependency Graph: Pipeline, Fan-out, and Fan-in

A workflow can be represented as:

```text
                  loadUser(id)
                 /     |       \
                /      |        \
       greet(user)  loadProfile  loadPreferences
                \       \       /
                 \      combine(profile, preference)
                  \               /
                   \             /
                     combine(page)
                          |
                    final result
```

The graph here has:

- **Nodes:** stages or computations to be completed.
- **Edges:** the relationship “output of node A triggers node B” or “B needs value A.”
- **Pipeline:** A → B → C, steps with sequential data dependencies.
- **Fan-out:** one result from A is used by multiple steps B, C, D. B and C do not necessarily depend on each other.
- **Fan-in:** two or more branches combine into a later step, such as `thenCombine` or `allOf`.
- **Terminal boundary:** where the result is exposed out of an API, or where the caller actively waits for/reads the result.

In practice, the graph is usually designed as a **DAG (directed acyclic graph)**. If a self-dependency cycle is accidentally created, a stage may never complete because it is waiting for its own result. `CompletionStage` is not a tool that automatically detects every dependency cycle in a business graph.

**Important:** A dependency only specifies **when** a stage becomes eligible to run. It **does not by default guarantee** execution order between two independent branches, a specific thread, or execution duration. If two branches complete concurrently, the observed callback order may differ across runs; correct code must rely on the **final value/result**, not on the `println` order of branches.

## 4. Three Basic Trigger Groups in CompletionStage

| Group | Trigger condition | Typical APIs | Example |
| --- | --- | --- | --- |
| **Single upstream** | Stage A completes **normally** | `thenApply`, `thenAccept`, `thenRun`, `thenCompose` | Compute display name after getting user |
| **Both upstreams** | Both A and B complete **normally** | `thenCombine`, `thenAcceptBoth`, `runAfterBoth` | Combine profile and configuration |
| **Either upstream** | One **normal** result becomes available per contract | `applyToEither`, `acceptEither`, `runAfterEither` | Use the first result meeting the condition |
| **Normal or error** | Stage completes in either direction | `handle`, `whenComplete` | Normalize result or log |
| **Error only** | Stage completes exceptionally | `exceptionally`, `exceptionallyCompose` | Fallback/recovery |

Every continuation creates **a new stage**. The words in the API names mean:

- `apply` — receives data and **returns a new value**, whose type can change from T to U.
- `accept` — receives data and **executes an action**; the stage result is `Void`.
- `run` — runs a `Runnable` **without receiving previous data**; the stage result is `Void`.
- `compose` — the function returns **another CompletionStage**; the result is flattened into one logical stage.
- `Combine` — receives two values from two independent stages and returns a combined value.
- `Async` — requests that the continuation be scheduled according to the implementation's async mechanism or a specified executor.

Not every name with “Then” means it runs on a new thread. A regular `thenApply` may run on the thread that completed the upstream or the registering caller, depending on state and implementation. Only rely on specific API guarantees, not on the outcome of a single run.

## 5. `thenApply`: Transforming a Value After Upstream Success

This is the most basic form:

```java
CompletionStage<String> name =
        getUser(userId).thenApply(User::name);
```

This snippet is an example **inside a service that already has `getUser`, `userId`, and `User`**. `thenApply` only runs when `getUser` completes normally. If loading the user fails, the `name` stage completes exceptionally (unless an appropriate recovery step exists) and the callback does not run.

A standalone example inside a method:

```java
CompletionStage<Integer> start = CompletableFuture.completedFuture(5);

CompletionStage<Integer> doubled = start.thenApply(n -> n * 2);
CompletionStage<String> printable = doubled.thenApply(Object::toString);
// When retrieving the result: "10".
```

### 5.1. Input/output data types

This can be summarized as:

```text
CompletionStage<T>
     .thenApply(Function<T,U>)
        => CompletionStage<U>
```

`Function<T,U>` returns **a regular U**. If the function itself returns a `CompletionStage<U>`, the result of `thenApply` will be **a stage nested inside a stage**. This is why `thenCompose` is needed in the next section.

### 5.2. Where should side effects live?

`thenApply` is suited for data transformation. If the goal is only to send a log/metric or invoke an action with no return value, `thenAccept` or `whenComplete` can express the intent more clearly, depending on the purpose and error policy.

Do not put hard-to-roll-back side-effect logic inside `thenApply` and assume that because it is “async” it will automatically be retried, transactional, or synchronized. `CompletionStage` only coordinates completion; it does not manage transactions.

## 6. `thenCompose`: When the Next Step Produces Another Asynchronous Task

When step B **can only start after A provides data**, and B **returns a CompletionStage**, use `thenCompose`:

```java
CompletionStage<User> user = loadUser(id, executor);

CompletionStage<Profile> profile =
        user.thenCompose(u -> loadProfile(u, executor));
```

The `loadProfile` method is called once the user finishes loading and returns a stage for the profile result. `thenCompose` returns a stage representing the final result of that task, without requiring a blocking `join()` in the middle.

### 6.1. The nested-stage pitfall

**Incorrect result type if unintended:**

```java
CompletionStage<CompletionStage<Profile>> nested =
        user.thenApply(u -> loadProfile(u, executor));
```

Here `thenApply` does not automatically “wait” for the returned stage; its value U is literally a `CompletionStage<Profile>` object. You have to unwrap an extra layer.

**Correct:**

```java
CompletionStage<Profile> flat =
        user.thenCompose(u -> loadProfile(u, executor));
```

Similarly, the type diagram:

```text
thenApply:   T -> CompletionStage<U>  => CompletionStage<CompletionStage<U>>
thenCompose: T -> CompletionStage<U>  => CompletionStage<U>
```

This is a **flatten** operation analogous in type shape to `Optional.flatMap`/`Stream.flatMap`, while its execution semantics remain asynchronous completion.

### 6.2. Do not use `join()` inside `thenApply` to fake compose

**Anti-pattern:**

```java
CompletionStage<Profile> bad =
        user.thenApply(u -> loadProfile(u, executor)
                              .toCompletableFuture()
                              .join());
```

This illustrative snippet can **block the thread running the callback**. If the pool is small and the child task needs that same pool, the risk of resource starvation or deadlock increases.

**Fix:** `user.thenCompose(u -> loadProfile(u, executor))` does not block a thread waiting for the child result. Especially on servers handling many requests, keeping the compose graph instead of inserting intermediate `get()`/`join()` calls keeps the model clear and easier to manage.

### 6.3. Does `thenComposeAsync` make the child task faster?

`thenComposeAsync(fn,executor)` requests that **the callback creating the child stage itself** be submitted to the executor. It does not dictate the executor for all work inside the returned stage. If `fn` calls another async API, that API's executor still follows how it was designed.

Do not interpret `thenComposeAsync` as “forcing the child stage to run on a new thread at all costs,” nor as inherently faster than `thenCompose`. Choose Async when you need a scheduling boundary, proper separation of CPU/blocking work, or executor control.

## 7. Fan-out: One Result Feeding Multiple Branches

You can use one stage as the upstream for multiple dependents:

```java
CompletionStage<User> user = loadUser(id, executor);

CompletionStage<String> display =
        user.thenApply(u -> "Hello " + u.name());

CompletionStage<Profile> profile =
        user.thenCompose(u -> loadProfile(u, executor));

CompletionStage<String> theme =
        user.thenCompose(u -> loadTheme(u.id(), executor));
```

When `user` completes normally, all three continuations have the opportunity to start. The two branches loading profile and theme are **independent once the user is available**; they can proceed nearly in parallel if the APIs/executors actually support it.

**No execution order is guaranteed between branches.** `display`, `profile`, and `theme` are not specified to complete in the order they are registered in code. If business logic requires profile before theme, you must express the true dependency, such as `profile.thenCompose(p -> ...)`. Do not infer execution order from the line order of attaching stages.

### 7.1. Fan-out does not mean the upstream task runs multiple times

The dependents are attached to **the same user stage**. When user completes, each corresponding continuation is triggered per the contract. This differs from calling `loadUser` three times and creating three new stages.

When you want to avoid duplicate user loading, create **one shared stage** first and use it across branches. However, do not default to sharing every `CompletableFuture` long-term like a cache: you need policies for expiration, errors, memory retention, and lifecycle.

### 7.2. Distinguishing concurrency and parallelism

- **Concurrency**: multiple tasks can make progress interleaved or concurrently.
- **Parallelism**: multiple computations literally run at the same time across threads/CPUs.
- A CompletionStage graph describes **completion dependencies**, and does not by itself guarantee parallelism.
- A single-threaded executor may run dependents sequentially even though they are two logically independent branches.
- With true asynchronous I/O, work can wait on the network without occupying a thread, but this depends on the I/O API's implementation, not on CompletionStage alone.

## 8. Fan-in: `thenCombine` Waiting for Both Results

When two branches must both succeed, they can be combined:

```java
CompletionStage<String> summary =
        profile.thenCombine(theme,
                (p, t) -> p.city() + " [" + t + "]");
```

`thenCombine` creates a stage that triggers the BiFunction when **both** stages complete normally. It does not matter whether profile or theme finishes first; the function is called once both values are available.

Diagram:

```text
                 loadProfile(user) ----\
                                       thenCombine ---> summary
                 loadTheme(userId) ----/
```

It can then be combined further with title:

```java
CompletionStage<String> page = title.thenCombine(
        summary, (a, b) -> a + " | " + b);
```

If either branch fails, the dependent requiring both **does not run the combining function with a missing value**; the result carries an exceptional completion. If both fail, **you should not rely on which cause is chosen** to appear on the combined stage.

### 8.1. Choosing variants when no return data is needed

- `thenCombine(other, BiFunction)`: needs **two results**, produces a new result U.
- `thenAcceptBoth(other, BiConsumer)`: needs two results to perform an action, stage returns `Void`.
- `runAfterBoth(other,Runnable)`: only needs to know both completed normally, without using their results.
- The `...Async` variants add scheduling on the default executor or a specified executor.

Choose the API based on **dependencies and output type**, not on a feeling that “Combine sounds more powerful.”

### 8.2. When is `thenCombine` better than two `thenCompose` calls?

Suppose profile and theme **do not depend on each other once user is known**. If you write:

```java
user.thenCompose(u -> loadProfile(u, executor)
        .thenCompose(p -> loadTheme(u.id(), executor)
                .thenApply(themeValue -> combine(p, themeValue))));
```

then loadTheme only starts **after loadProfile completes**. This is a sequential dependency chain created by the code, even though the business logic does not require it.

It is better to create two branches from `user` and then `thenCombine`, allowing both tasks to start after the same upstream without forcing them to wait on each other. Actual performance still depends on the executor, network, connection counts, and resources.

## 9. `CompletableFuture.allOf`: A Barrier for Multiple Tasks

`CompletableFuture.allOf(f1,f2,...,fn)` is a **static method on CompletableFuture**, not part of the `CompletionStage` interface. It creates a `CompletableFuture<Void>` that completes when all passed-in futures have completed; if any future fails, the barrier also completes exceptionally.

```java
CompletableFuture<Integer> quantity =
        CompletableFuture.completedFuture(3);
CompletableFuture<Integer> unitPrice =
        CompletableFuture.completedFuture(20);

CompletableFuture<Integer> total =
        CompletableFuture.allOf(quantity, unitPrice)
                .thenApply(ignored -> quantity.join() * unitPrice.join());
// total.join() == 60
```

The reason the `join()` calls inside this callback are acceptable: the callback only runs **after `allOf` has completed normally**, meaning the constituent futures have succeeded. They already have values; there is no blocking to wait for unfinished work. Do not copy this pattern into calling `join()` anywhere before the barrier.

### 9.1. `allOf` does not automatically collect results into a List

`allOf` returns `CompletableFuture<Void>`, **not** `CompletableFuture<List<T>>`. To get a list of results in a deterministic order, you must keep the individual futures and collect them after the barrier.

Example:

```java
List<CompletableFuture<String>> futures = List.of(
        CompletableFuture.completedFuture("A"),
        CompletableFuture.completedFuture("B"));

CompletableFuture<List<String>> grouped =
        CompletableFuture.allOf(
                futures.toArray(CompletableFuture[]::new))
            .thenApply(ignored -> futures.stream()
                    .map(CompletableFuture::join)
                    .toList());
// [A, B]
```

`Stream.toList()` requires Java 16+, so the sample code in this article uses Java 17+. The resulting list follows the order of `futures`, not the order in which the futures completed.

**Note:** if there are very many futures created in a burst, `allOf` **does not limit concurrency by itself**; you must design fan-out limits at the source or via an executor/semaphore/rate limiter to avoid firing tens of thousands of requests simultaneously.

### 9.2. allOf with errors

If one future fails, the barrier also fails, and the `thenApply` callback attached after the barrier does not run normally. If you want the workflow to continue with partial results, **proactively recover each branch** with `exceptionally`/`handle` or model a `Result<T>`/sealed type before collecting. Do not implicitly treat `allOf` like “allSettled” from other platforms.

### 9.3. allOf with an empty array

`CompletableFuture.allOf()` with no arguments returns a future already completed with `null`. This is useful for an empty task set, though business logic may still want to return an empty list rather than a dataless “successful aggregation.”

## 10. `applyToEither`, `acceptEither`, and `anyOf`: Only One Branch Needed

When business logic can use **one successful result** from two stages of compatible types:

```java
CompletionStage<Integer> chosen =
        first.applyToEither(second, value -> value * 3);
```

Variants:

- `applyToEither(other, Function)`: takes one value from a stage that completes normally and computes U.
- `acceptEither(other, Consumer)`: processes the value from a stage that completes normally, returning a Void stage.
- `runAfterEither(other, Runnable)`: runs an action upon normal completion of either stage, without receiving a value.

Deterministic example:

```java
CompletableFuture<Integer> first =
        CompletableFuture.completedFuture(4);
CompletableFuture<Integer> unresolved = new CompletableFuture<>();

int result = first.applyToEither(unresolved,
        value -> value * 3).join();
// 12
```

This example avoids races by using `first` already completed. In practice, two competing stages may complete nearly simultaneously, so **you must not rely on selection order**. `applyToEither` also **does not** automatically cancel the losing task.

### 10.1. Errors in an “either” branch: understanding the exact guarantees

Under the `CompletionStage` contract, if one of the two stages fails and the other completes normally, there is no general guarantee that an “either” dependent will wait for and prefer the succeeding one across all implementations/timings. Do not use `applyToEither` as an “automatically ignore errors from the faster branch” strategy without testing and defining error handling.

If the true goal is to **return the first successful result while ignoring per-branch errors**, you need to design an explicit coordination mechanism, or turn errors into structured results and select by policy. “First completion of any kind” also differs from “first normal completion.”

### 10.2. How is `CompletableFuture.anyOf` different?

`CompletableFuture.anyOf(f1,f2,...)` creates a `CompletableFuture<Object>` that completes according to **whichever future completes first**, whether normal **or exceptional**. Because the output type is `Object`, you can lose type safety if you pass futures of different types and cast the result arbitrarily.

```java
CompletableFuture<String> a = CompletableFuture.completedFuture("OK");
CompletableFuture<String> b = new CompletableFuture<>();

Object value = CompletableFuture.anyOf(a, b).join();
// "OK" in this example where b is still pending and a is already completed.
```

`anyOf` with no arguments returns an **uncompleted** future, so it can hang code if someone calls `join()` on it with no source of completion. Always consider the empty-source case.

**In summary:** `applyToEither` is useful when two stages of type T race and you need to map the result; `anyOf` can coordinate multiple CompletableFutures and returns Object. Do not treat them as retry, consensus, or automatic cancellation systems.

## 11. Synchronous, Async, Executor: What Actually Runs Where?

Each continuation typically has three ways to be registered:

```java
stage.thenApply(fn);
stage.thenApplyAsync(fn);
stage.thenApplyAsync(fn, executor);
```

This is an illustrative snippet assuming `stage`, `fn`, and `executor` already exist.

| Form | Core meaning |
| --- | --- |
| `thenApply(fn)` | Continuation carries no separate async scheduling request; may run on the thread completing upstream or the registering thread |
| `thenApplyAsync(fn)` | Scheduled via the implementation's **default asynchronous execution facility** |
| `thenApplyAsync(fn, executor)` | Scheduled via the supplied `Executor` |
| `thenComposeAsync(fn, executor)` | Schedules **creating the child stage** on the executor; the child stage still has its own executor/mechanism |
| `thenCombineAsync(other,fn,executor)` | Once both upstreams are ready, the combining callback is submitted to the executor |

Standard `CompletableFuture` uses `ForkJoinPool.commonPool()` for static async factories and `Async` callbacks without an executor, with some configuration-based fallback policies. However, **the `CompletionStage` interface does not commit to a single shared thread pool across all implementations**. For server systems, passing an explicit executor helps manage resources and observe behavior better.

### 11.1. Without Async does not mean “always runs on the current thread”

If the upstream has not completed yet, `thenApply` registers the callback and returns, and the callback may later run on the thread that completes the upstream. If the upstream has already completed, attaching the callback may cause it to run immediately in the caller. Therefore, do not include logic relying on thread-locals, transaction contexts, or assumed thread names without a formal context propagation mechanism.

### 11.2. Async does not automatically make a blocking operation non-blocking

`CompletableFuture.supplyAsync(() -> blockingHttpCall(), pool)` still occupies a thread in the pool while `blockingHttpCall` waits on I/O. It only **moves the blocking off the calling thread** onto the thread pool.

If using an async HTTP client or event loop, use an API that genuinely returns a `CompletionStage`. Do not wrap every blocking call in `supplyAsync` and claim the system is non-blocking. Thread, connection, queue, and timeout limits still need to be designed.

### 11.3. Avoiding deadlock from the same small executor

A classic anti-pattern:

```java
CompletableFuture<Integer> computed =
        CompletableFuture.supplyAsync(() -> {
            CompletableFuture<Integer> child =
                    CompletableFuture.supplyAsync(() -> 7, oneThreadPool);
            return child.join(); // Blocks the only thread of oneThreadPool.
        }, oneThreadPool);
```

This is an **illustrative anti-pattern** requiring `Executor oneThreadPool` to already exist. If the single thread is blocked waiting on `child.join()`, the child task is waiting for that very same thread in order to run. The result can be deadlock.

Replace it with a graph:

```java
CompletionStage<Integer> computed =
        CompletableFuture.completedFuture(1)
            .thenCompose(n ->
                CompletableFuture.supplyAsync(() -> 7, oneThreadPool));
```

Here, connecting the stages does not block the callback thread waiting for the child; an executable executor is still needed. In production, sizing, queues, request limits, and shutdown must be defined, not just syntax fixes.

### 11.4. Do Java 21+ virtual threads eliminate dependency graphs?

No. Virtual threads can be helpful when using blocking APIs in a thread-per-task model, but **dependency semantics** and the need to coordinate multiple sources still matter. `CompletionStage` does not become legacy just because modern Java has virtual threads. Choose the model suited to your application and JDK version; do not mix blocking I/O, cancellation, and timeouts under assumptions not present in the contract.

## 12. Normal Completion and Errors: How Does the Graph Transition State?

When an upstream completes normally:

- `thenApply`, `thenCompose`, `thenAccept`, `thenRun` have the opportunity to execute their callbacks.
- A callback may succeed and produce a new result.
- A callback may also throw an exception, causing the **dependent stage** to complete exceptionally.

When an upstream completes exceptionally:

- Continuations that **require a normal upstream** generally **do not run their callbacks**.
- Exceptional completion propagates down to unrecovered dependents; causes are typically wrapped in `CompletionException` at certain boundaries.
- Error-handling callbacks like `exceptionally`, `handle`, and `whenComplete` are triggered according to their own semantics.

Example:

```java
AtomicInteger counter = new AtomicInteger();

CompletableFuture<Integer> source =
        CompletableFuture.failedFuture(
                new IllegalStateException("service down"));

CompletionStage<Integer> skipped = source.thenApply(value -> {
    counter.incrementAndGet();
    return value * 2;
});

int fallback = skipped.exceptionally(error -> 42)
        .toCompletableFuture().join();
// counter.get() == 0
// fallback == 42
```

`failedFuture` was added in Java 9; it is included in the full Java 17+ program in section 17. It shows that the `thenApply` callback is not invoked when the upstream has already failed, yet downstream recovery can still provide a fallback result.

### 12.1. An error from a callback is also an error of a dependent stage

```java
CompletionStage<Integer> failedTransform =
        CompletableFuture.completedFuture(5)
            .thenApply(value -> {
                throw new IllegalArgumentException("bad value");
            });
```

This snippet creates a failed dependent because the callback throws an exception. `thenApply` does not directly throw the exception to the caller at the attachment call in all cases; observe errors through the dependent's result and handle them in the right place.

**Do not ignore the returned stage.** If you have `stage.thenAccept(value -> sendMessage(value))` and no one retains/observes the returned dependent, an exception in `sendMessage` may go unhandled under the business contract. For important actions, attach logging, recovery, or propagate the stage to the boundary.

## 13. Distinguishing `exceptionally`, `handle`, `whenComplete`, `exceptionallyCompose`

| API | When does the callback run? | What does it return? | When to use? |
| --- | --- | --- | --- |
| `exceptionally(fn)` | Only when upstream **fails** | Fallback value of **the same type T** | Synchronous default/fallback |
| `handle((value,error)->...)` | When upstream succeeds **or fails** | Value of any type **U** | Normalize to Result, convert error to data |
| `whenComplete((value,error)->...)` | Both normal **or error** | New stage **preserving upstream result/error** if callback does not throw | Observational logging/metrics/cleanup |
| `exceptionallyCompose(fn)` | Only when upstream fails | `CompletionStage<T>` as fallback work, flattened | Asynchronous retry/fallback |
| `exceptionallyAsync` | On error with async execution request | Fallback value T | Separately scheduled synchronous recovery |
| `exceptionallyComposeAsync` | On error and fallback stage created async | Combined stage | Scheduled asynchronous recovery |

### 13.1. `exceptionally`: replacing an error with a fallback value

```java
CompletionStage<Integer> safe = failure
        .exceptionally(error -> 42);
```

This is an illustrative snippet with `failure` of type `CompletionStage<Integer>`. If upstream succeeded, the callback does not run; the result passes through untouched along the success path. If upstream failed, the callback returns 42 and the **new stage** completes normally with 42.

**Where you place recovery matters:** if you attach `exceptionally` to the stage containing a parse step, you can choose a fallback for parse errors. If you attach `exceptionally` **at the end of the graph**, it can catch errors from many earlier branches and mask specific causes. Only recover errors that the business rules allow; do not treat every Throwable as equivalent to “no data.”

### 13.2. `handle`: always receives (value, error)

```java
CompletionStage<Integer> recovered = failure.handle(
        (value, error) -> error == null ? value : -1);
```

When upstream succeeds, `error == null` and `value` may be null if T allows it. When upstream fails, `error != null`. **Do not check `value == null` to infer an error**, because null can be a normal result.

`handle` allows changing the type:

```java
record Outcome<T>(T value, Throwable failure) {}

CompletionStage<Outcome<Integer>> result =
        source.handle(Outcome::new);
```

This snippet requires `source` of type `CompletionStage<Integer>`, using Java 17+ for `record`. The result turns errors into structured data rather than catching exceptions at the boundary, if that is the designed contract.

### 13.3. `whenComplete`: observing, not recovering

```java
CompletionStage<Integer> observed = source.whenComplete(
        (value, error) -> {
            if (error != null) {
                metrics.incrementFailures();
            }
        });
```

This snippet assumes `source` and `metrics` already exist. `whenComplete` returns a new stage carrying the same result/error as upstream if the callback does not throw an additional exception. If you only log with `whenComplete`, the error **still needs to be handled elsewhere**.

If the `whenComplete` callback itself throws an error:

- Upstream succeeded → the new dependent can fail due to the callback.
- Upstream already failed → the upstream error is **preserved with priority** per the contract, rather than being replaced by default by the callback's new exception.

Keep observation callbacks simple and avoid error-prone operations so they do not obscure the main flow.

### 13.4. `exceptionallyCompose`: recovery that also returns a stage

When the fallback needs to call another async service:

```java
CompletionStage<User> recovered = primaryUser()
        .exceptionallyCompose(error -> backupUser());
```

This is an illustrative snippet with two functions `primaryUser`/`backupUser` returning `CompletionStage<User>`. It works similarly to `thenCompose` but on the **error branch**: it creates a fallback stage and flattens it. This method has been available since **Java 12**, suitable for Java 17+ and modern JDKs.

Do not use `exceptionally(error -> backupUser())` when upstream has type `User`: that callback returns `CompletionStage<User>` rather than `User`; you need `exceptionallyCompose` or another coordination strategy. And **do not perform infinite retries** when a service fails; apply attempt limits, timeouts, idempotency, and circuit breakers per product requirements.

## 14. `join`, `get`, and Waiting Boundaries

`CompletionStage` does not define blocking operations; `CompletableFuture` has:

- `join()`: returns the result or throws unchecked `CompletionException` (or `CancellationException` when cancelled) and may block until completion.
- `get()`: per `Future`, may throw checked `InterruptedException`/`ExecutionException`.
- `get(timeout, unit)`: waits up to a given duration, and may throw `TimeoutException` without **automatically completing the future**.
- `toCompletableFuture()`: on CompletionStage, provides a corresponding CompletableFuture; an implementation **may** return the object itself if it is already a CompletableFuture, or another object preserving completion properties.

**Rule:** Only wait at a **boundary that truly must deliver results to a blocking interface** (e.g., a CLI program exiting, a blocking endpoint with a clear timeout). Do not insert `join` in between every dependent step, as doing so loses composition benefits and easily causes thread pool starvation.

### 14.1. `join()` in the demo's main is not a template for every callback

The program in section 17 has `page.toCompletableFuture().join()` **once where the result is printed** to ensure deterministic stdout. The inner stages are still chained asynchronously. That is an intentional boundary; it does not mean every business service in production should call `join()` before returning.

With Spring MVC/WebFlux or other frameworks, you must follow the framework's threading/reactive mechanisms; this article assumes no specific framework environment.

### 14.2. Exception wrappers at the boundary

An original exception thrown inside a Supplier/Function may be observed as a `CompletionException`, with `getCause()` holding the useful underlying cause. `get()` typically wraps it in `ExecutionException`, which also has a cause. Do not rely on the exact message string generated by the JVM; test the type and cause.

If logging is needed, avoid logging the error repeatedly at every node and causing log spam. Choose an appropriate logging point while preserving the cause for debugging.

## 15. Cancellation Does Not Automatically Stop Already-Running Work

`CompletableFuture.cancel(boolean mayInterruptIfRunning)` completes the target future with `CancellationException` if it has not yet completed. For `CompletableFuture`, the `mayInterruptIfRunning` parameter **has no effect in interrupting work** under this implementation's contract; it does not own a specific thread to consistently interrupt.

Do not deduce that calling `cancel(true)` guarantees immediately stopping an ongoing network request, CPU task, or blocking I/O. Cancellation on a CompletableFuture is a **completion state change**, not a replacement for an underlying task cancellation mechanism.

### 15.1. Cancelling parent and cancelling child go in different directions

When an upstream CompletableFuture is cancelled, uncompleted dependents will generally receive a corresponding exceptional completion. However, **cancelling a child dependent alone does not automatically cancel the upstream parent**.

Deterministic example:

```java
CompletableFuture<Integer> parent = new CompletableFuture<>();
CompletableFuture<Integer> child =
        parent.thenApply(x -> x + 1);

boolean cancelled = child.cancel(true);
boolean parentStillPending = !parent.isDone();
parent.complete(9);

// cancelled == true
// parentStillPending == true
// parent.join() == 9
// child.isCancelled() == true
```

This is especially important when **multiple branches share a single upstream**. If one caller stops waiting for result A, you must not automatically cancel an upstream that other callers or branches still need, unless the ownership policy permits it.

### 15.2. Deadlines, timeouts, and the underlying task

Since Java 9, `CompletableFuture` has:

- `orTimeout(timeout,unit)`: if not completed by the deadline, completes **that CompletableFuture itself** exceptionally with `TimeoutException`.
- `completeOnTimeout(value,timeout,unit)`: if not completed by the deadline, completes **that CompletableFuture itself** with the fallback value.
- `get(timeout,unit)`: the caller only **waits for a limited time**, without automatically making the future complete after waiting expires.

Example:

```java
CompletableFuture<String> fetch = startFetch();
CompletableFuture<String> bounded =
        fetch.orTimeout(2, TimeUnit.SECONDS);
```

This is an illustrative snippet with `startFetch` defined outside the example. **`bounded` essentially refers to `fetch` itself**, not an independent timeout stage. If `fetch` is shared by multiple branches, adding `orTimeout` to it will affect all shared branches when the deadline arrives.

A timeout also **does not guarantee interrupting** the underlying I/O/CPU task. For HTTP/network/database calls, you need to coordinate the client's own timeout and cancellation if the API supports it, avoiding timed-out requests continuing to consume resources.

### 15.3. When a graph has multiple branches, where does a timeout apply?

- If the timeout is for the **entire request**, apply it at the workflow boundary or create a separate result stage with an overall policy.
- If the timeout is specifically for **one service call**, apply it on that service's stage (after considering sharing/ownership).
- If a branch has a fallback, ensure the fallback does not push past the overall deadline.
- When implementing retries, the total duration of all attempts and backoff needs to stay within the defined policy.

`CompletionStage` **does not automatically create a “structured scope”** that closes/cancels all child branches along a request's lifecycle. Tracking resources remains the application's responsibility.

## 16. Executor Lifecycle, System Load, and Data Safety

### 16.1. Managing ExecutorService

If creating a dedicated `ExecutorService`:

```java
ExecutorService pool = Executors.newFixedThreadPool(3);
try {
    // Build and consume the graph.
} finally {
    pool.shutdown();
}
```

This is a condensed form. In the full program, the example also uses `awaitTermination` to check shutdown. In real services, pools are usually **injected and centrally managed** in the application lifecycle; do not create a new pool for every HTTP request without reason.

### 16.2. Choosing a pool for the workload type

- **CPU-bound:** pool size is usually tied to CPU capacity and scheduling policies.
- **Blocking IO:** need to control the number of waiting tasks, limit queues, limit connections, and set timeouts. A small compute pool is not the right place for long blocking calls.
- **True Async IO:** prefer APIs that do not occupy threads while waiting, though you still need to bound request counts and underlying resources.
- **Very lightweight tasks:** do not force every `thenApply` into `thenApplyAsync` when scheduling overhead is unnecessary.

Do not assume “more threads is always faster.” Measure the actual workload and monitor queue length, latency, saturation, and error rate.

### 16.3. Large fan-out has no default backpressure

If a stage spawns thousands of downstream tasks as soon as it completes, `CompletionStage` does not automatically limit rate, depth, or breadth. You can hit executor saturation, external API rate limits, out-of-memory errors from retaining too many futures, or inability to serve other requests.

You need to design:

- Concurrency limits (semaphores, bounded worker queues, rate limiters).
- Pagination/batching of work.
- Timeouts and real cancellation capability for background tasks.
- Resource release and clearing references to stages/callbacks after completion.
- Observing error/timeout paths on **every critical branch**.

### 16.4. Side effects and shared mutable data

Stages A and B may run on two different threads. If both modify the same `ArrayList` or mutable object, a **data race** can occur. Use immutable snapshots, synchronization mechanisms, or appropriate concurrent structures.

A dependency-correct graph does not automatically make application objects thread-safe. For example, `thenCombine` guarantees both stages have results when the callback is invoked, but does not mean the two preceding stages could not dangerously mutate shared state concurrently.

## 17. Complete Java 17+ Program: Pipeline, Fan-out/Fan-in, Errors, and Cancellation

Create the file **`CompletionStageGraphDemo.java`** with the following content. Every value used for output is deterministic, the executor is shut down, thread names are not printed, and output does not depend on completion order between two branches.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class CompletionStageGraphDemo {
    record User(int id, String name) {}
    record Profile(int userId, String city) {}

    static void check(boolean ok, String label) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    static CompletionStage<User> loadUser(int id, Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> new User(id, "Lan"), executor);
    }

    static CompletionStage<Profile> loadProfile(
            User user, Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> new Profile(user.id(), "Ha Noi"), executor);
    }

    static CompletionStage<String> loadTheme(
            int userId, Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> "dark", executor);
    }

    public static void main(String[] args)
            throws InterruptedException {
        ExecutorService pool = Executors.newFixedThreadPool(3);

        try {
            // One upstream, three branches depending on the user result.
            CompletionStage<User> user = loadUser(7, pool);

            CompletionStage<String> title =
                    user.thenApply(u -> "Hello " + u.name());
            CompletionStage<Profile> profile =
                    user.thenCompose(u -> loadProfile(u, pool));
            CompletionStage<String> theme =
                    user.thenCompose(u -> loadTheme(u.id(), pool));

            // Combine only when both results are ready.
            CompletionStage<String> details =
                    profile.thenCombine(theme,
                            (p, t) -> p.city() + " [" + t + "]");
            CompletionStage<String> page =
                    title.thenCombine(details,
                            (t, d) -> t + " | " + d);

            String result = page.toCompletableFuture().join();
            check(result.equals("Hello Lan | Ha Noi [dark]"),
                    "page");
            System.out.println("page=" + result);

            // thenApply returns a value, thenCompose flattens the child stage.
            CompletionStage<Integer> five =
                    CompletableFuture.completedFuture(5);
            System.out.println("mapped=" +
                    five.thenApply(x -> x * 2)
                            .toCompletableFuture().join());
            System.out.println("composed=" +
                    five.thenCompose(x ->
                            CompletableFuture.completedFuture(x * 2))
                            .toCompletableFuture().join());
            System.out.println("explicitExecutorResult=" +
                    five.thenApplyAsync(x -> x + 1, pool)
                            .toCompletableFuture().join());

            // thenAccept consumes data, stage result is Void.
            AtomicInteger received = new AtomicInteger(-1);
            five.thenAccept(received::set)
                    .toCompletableFuture().join();
            System.out.println("thenAcceptValue=" + received.get());

            CompletableFuture<Integer> qty =
                    CompletableFuture.completedFuture(3);
            CompletableFuture<Integer> unit =
                    CompletableFuture.completedFuture(20);
            int total = CompletableFuture.allOf(qty, unit)
                    .thenApply(ignored ->
                            qty.join() * unit.join())
                    .join();
            System.out.println("allOfTotal=" + total);

            // One branch already completed, either result is deterministic.
            CompletableFuture<Integer> one =
                    CompletableFuture.completedFuture(4);
            CompletableFuture<Integer> unresolved =
                    new CompletableFuture<>();
            int chosen = one.applyToEither(
                    unresolved, value -> value * 3).join();
            System.out.println("eitherResult=" + chosen);

            // Upstream failure causes thenApply not to run.
            CompletableFuture<Integer> failed =
                    CompletableFuture.failedFuture(
                            new IllegalStateException("service down"));
            AtomicInteger invoked = new AtomicInteger();
            CompletionStage<Integer> skipped =
                    failed.thenApply(value -> {
                        invoked.incrementAndGet();
                        return value * 2;
                    });

            int fallback = skipped.exceptionally(error -> 42)
                    .toCompletableFuture().join();
            System.out.println("failedDownstreamRuns=" +
                    invoked.get());
            System.out.println("exceptionallyFallback=" + fallback);
            System.out.println("handleFallback=" +
                    failed.handle(
                            (value, error) -> error == null ? value : -1)
                            .join());
            System.out.println("exceptionallyComposeFallback=" +
                    failed.exceptionallyCompose(error ->
                            CompletableFuture.completedFuture(77))
                            .join());

            // whenComplete only observes, does not clear the error.
            AtomicInteger observed = new AtomicInteger();
            CompletionStage<Integer> observedFailure =
                    failed.whenComplete(
                            (value, error) ->
                                    observed.incrementAndGet());
            boolean propagated = false;
            try {
                observedFailure.toCompletableFuture().join();
            } catch (CompletionException expected) {
                propagated = true;
            }
            check(propagated, "propagate");
            System.out.println("whenCompleteObserved=" +
                    observed.get());
            System.out.println("whenCompleteStillFailed=" +
                    propagated);

            // Cancelling the child stage alone does NOT auto-cancel the parent stage.
            CompletableFuture<Integer> upstream =
                    new CompletableFuture<>();
            CompletableFuture<Integer> child =
                    upstream.thenApply(value -> value + 1);
            boolean cancelled = child.cancel(true);
            boolean parentStillPending = !upstream.isDone();
            upstream.complete(9);

            check(cancelled && child.isCancelled()
                    && parentStillPending,
                    "independent cancellation");
            System.out.println("cancelChildLeavesParentPending=" +
                    parentStillPending);
            System.out.println("parentValueAfterCancel=" +
                    upstream.join());
            System.out.println("childCancelled=" +
                    child.isCancelled());

            System.out.println("ALL CHECKS PASSED");
        } finally {
            pool.shutdown();
            check(pool.awaitTermination(
                    5, TimeUnit.SECONDS), "executor shutdown");
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac CompletionStageGraphDemo.java
java CompletionStageGraphDemo
```

**Exact stdout (independent of branch completion order):**

```text
page=Hello Lan | Ha Noi [dark]
mapped=10
composed=10
explicitExecutorResult=6
thenAcceptValue=5
allOfTotal=60
eitherResult=12
failedDownstreamRuns=0
exceptionallyFallback=42
handleFallback=-1
exceptionallyComposeFallback=77
whenCompleteObserved=1
whenCompleteStillFailed=true
cancelChildLeavesParentPending=true
parentValueAfterCancel=9
childCancelled=true
ALL CHECKS PASSED
```

### 17.1. Explaining each group in the example

**Pipeline and fan-out/fan-in:**

- `loadUser(7,pool)` produces `User(7,"Lan")`.
- `title` only needs user and creates `"Hello Lan"`.
- `profile` calls a new async stage and is combined via `thenCompose`.
- `theme` also depends on user ID but does not depend on profile.
- `details` waits for **both** profile and theme, then produces `"Ha Noi [dark]"`.
- `page` waits for title and details, creating `"Hello Lan | Ha Noi [dark]"`. The final print order is fixed by awaiting the final result, not by when branches complete.

**Apply, compose, explicit executor:**

- `thenApply(x->x*2)` turns 5 into 10.
- `thenCompose(x->completedFuture(x*2))` flattens the child stage to yield 10.
- `thenApplyAsync(x->x+1,pool)` schedules the callback via the passed executor, resulting in 6. The demo **does not print thread names**, because the specific thread is not part of the result contract.

**Waiting for multiple tasks:**

- `allOf(qty,unit)` finishes after qty=3 and unit=20 succeed, then multiplies to 60.
- `applyToEither` picks the already `completedFuture(4)` branch `one`, yielding 12. The `unresolved` branch remains a separate future and is not automatically cancelled.

**Error handling:**

- `failedFuture` fails immediately, the downstream `thenApply` does not run, so the counter stays 0.
- `exceptionally` recovers with 42, `handle` with -1, `exceptionallyCompose` with a stage whose result is 77.
- `whenComplete` is invoked exactly once to observe the error, yet the returned stage still completes exceptionally; `join` throws `CompletionException`, which is caught.

**Cancellation:**

- Cancelling `child` neither completes nor cancels `upstream`.
- Afterward `upstream.complete(9)` still succeeds, so the parent holds value 9 while child remains in cancelled state.

### 17.2. Why use `AtomicInteger` even in a small example?

`AtomicInteger` is a holder with thread-safe update operations to record that a callback was invoked. Do not use unsafe mutable local variables captured by a lambda or a shared `int[]` across callbacks running on multiple threads. In production code, logging/metrics can use dedicated thread-safe APIs; the example uses AtomicInteger solely to demonstrate safe invocation counting.

## 18. Designing Services That Return CompletionStage Instead of Blocking Immediately

A graph-oriented API might look like:

```java
interface UserService {
    CompletionStage<User> findUser(int userId);
}

interface ProfileService {
    CompletionStage<Profile> findProfile(int userId);
}
```

These are illustrative interfaces with `User`/`Profile` declared in the domain. Callers can compose:

```java
CompletionStage<Profile> stage = users.findUser(id)
        .thenCompose(user ->
                profiles.findProfile(user.id()));
```

**Advantage:** caller code can compose further, apply timeouts, or handle errors without being forced to block immediately at the service boundary. However, note that the concrete `CompletionStage` type may be supplied by a framework/client; do not take an external instance, call `toCompletableFuture().complete(...)`, and assume you control the original upstream. `toCompletableFuture` may return an independent future preserving the same completion properties.

### 18.1. When a service has multiple sources

```java
CompletionStage<AccountView> view = accountService.fetch(id)
        .thenCompose(account -> {
            CompletionStage<Balance> balance =
                    balanceService.fetch(account.id());
            CompletionStage<Preferences> prefs =
                    preferenceService.fetch(account.userId());
            return balance.thenCombine(prefs,
                    (b, p) -> new AccountView(account, b, p));
        });
```

This is an **illustrative snippet** using service types/factories not declared in a full runnable program. It expresses:

1. Account is needed first to know the relevant IDs.
2. Afterward, Balance and Preferences do not depend on each other and can proceed concurrently.
3. AccountView is built only after both results are ready.

If Balance and Preferences share a need for some additional data, attach the dependency graph properly; avoid making unnecessary duplicate calls.

### 18.2. Attaching logging and policy-driven recovery

```java
CompletionStage<AccountView> safe = view
        .whenComplete((value, error) -> {
            if (error != null) {
                logger.warn("Unable to build account view", error);
            }
        })
        .exceptionally(error -> defaultView);
```

Illustrative snippet assuming `view`, `logger`, and `defaultView` exist. `whenComplete` **does not fix the error**; `exceptionally` returns the fallback. In production, only fall back when business policy allows; a security/authorization error should not be turned into a seemingly valid fake account view.

**Avoid forgetting to await or use the final result stage.** If you attach a callback to a stage and neither return nor monitor it, a late failure can be silently missed.

## 19. Unit Testing and Testing Dependencies

### 19.1. Using uncompleted CompletableFutures to control ordering

A dependency test does not need `Thread.sleep`:

```java
CompletableFuture<Integer> parent = new CompletableFuture<>();
AtomicInteger calls = new AtomicInteger();

CompletionStage<Integer> child = parent.thenApply(value -> {
    calls.incrementAndGet();
    return value + 1;
});

// At this point calls.get() == 0.
parent.complete(10);
// child.toCompletableFuture().join() == 11
// calls.get() == 1
```

Because parent completes only after the test calls `complete(10)`, the test can determine precisely **when** the callback becomes eligible to execute. For `Async` variants requiring an executor, wait for child completion using the appropriate API rather than immediately asserting the callback has already run on another thread.

### 19.2. Testing fan-in

To verify `thenCombine` requires both results:

```java
CompletableFuture<String> a = new CompletableFuture<>();
CompletableFuture<String> b = new CompletableFuture<>();

CompletionStage<String> both =
        a.thenCombine(b, (x, y) -> x + y);

a.complete("A");
// both.toCompletableFuture().isDone() == false.
b.complete("B");
// both.toCompletableFuture().join().equals("AB") == true.
```

No sleep or random thread scheduling is needed. This test proves the graph has the right dependency, not merely that it returns the right output when data is already present.

### 19.3. Testing error branches and fallbacks

- Complete the upstream exceptionally using `completeExceptionally` or `failedFuture`.
- Verify callbacks requiring success **do not run**.
- Verify `exceptionally`/`handle`/`exceptionallyCompose` produce the expected fallback result.
- Verify `whenComplete` only observes and the error still propagates.
- Verify a failure in one combined branch causes the fan-in stage to fail per contract.
- Verify cancelling a child does not automatically cancel the upstream.
- Test timeouts using controllable deadlines/policies, avoiding long sleeps that make CI slow or flaky.

### 19.4. Do not assert log order across branches

If two branches run on different executors, there is no guarantee branch A logs before branch B. Only assert **dependency order** and final output. For concurrency tests, use controlled latches/barriers or manually completed CompletableFutures; do not rely on `Thread.sleep(100)` for probabilistic “correct scheduling.”

### 19.5. Recommended test cases

| Test | Input data | Expected |
| --- | --- | --- |
| Upstream success | `completedFuture(5)` | thenApply → 10 |
| Compose child stage | 5 → future(10) | thenCompose → stage(10), not nested |
| Fan-out | one User | branches can use the same user result |
| Fan-in | two independent futures | thenCombine runs only when both succeed normally |
| allOf | quantity=3, price=20 | computes 60 after barrier |
| Either one branch ready | first=4, second=pending | applyToEither → 12 |
| Upstream failure | IllegalStateException | thenApply does not run; error propagates |
| Recovery | failedFuture | exceptionally=42, handle=-1 |
| Async recovery | fallback stage | exceptionallyCompose flattens |
| Observer | whenComplete | callback called, error still propagates |
| Cancel child | parent pending | parent not auto-cancelled |
| Cancel upstream | upstream.cancel | uncompleted dependents receive exceptional completion |
| Explicit executor | fixed thread pool | correct result, shuts down cleanly |
| Timeout | pending stage | correct API and error/fallback policy |
| Resources | many stages | no pool starvation, no unbounded retention |

## 20. Common Mistakes to Avoid

### Mistake 1: Using `thenApply` for a function returning CompletionStage

Leads to nested stages and potentially double unwrapping. **Fix:** use `thenCompose`.

### Mistake 2: Calling `join`/`get` inside a callback on a tight executor

Can starve the thread pool and cause deadlock. **Fix:** compose the graph using `thenCompose`, `thenCombine`, or `allOf`.

### Mistake 3: Assuming writing two callbacks in sequence means they run in order

Two dependents attached to the same upstream form a fan-out, **with no guaranteed relative order**. **Fix:** express the dependency directly if order is required.

### Mistake 4: Thinking `thenApplyAsync` means non-blocking

Async only schedules the callback on an executor; the callback can still block. **Fix:** distinguish async scheduling from true non-blocking I/O, and control pools.

### Mistake 5: Forgetting an Executor with heavy blocking I/O

The default common pool may be unsuitable for blocking workloads or isolation requirements. **Fix:** use an async I/O client or an appropriate executor and bound task counts.

### Mistake 6: Not managing executor lifecycle

Custom pools can keep threads alive long after requests end. **Fix:** own the pool clearly, shut it down according to lifecycle, and avoid unbounded pools.

### Mistake 7: Thinking `allOf` automatically returns `List<T>`

In reality it returns `CompletableFuture<Void>`. **Fix:** keep the list of futures and collect results after the barrier.

### Mistake 8: Using `anyOf` as “first success” with fallback

`anyOf` can complete exceptionally if the first future to finish fails; “either” semantics when one branch fails also depend on the contract. **Fix:** write a policy-driven success selector and track failures explicitly.

### Mistake 9: Using `whenComplete` like `catch`

`whenComplete` is an observer; errors usually keep propagating. **Fix:** use `exceptionally` or `handle` when recovery is actually needed.

### Mistake 10: Catching errors too early and turning everything into fake data

An upstream authorization/network failure can be masked by an indiscriminate fallback. **Fix:** classify errors by business domain and only recover acceptable errors.

### Mistake 11: Equating `null` with exceptional completion

A stage can complete normally with null. **Fix:** in `handle/whenComplete` check `error == null`, not `value == null`, to determine errors.

### Mistake 12: Thinking `cancel(true)` will interrupt the background task

With CompletableFuture, the `mayInterruptIfRunning` parameter does not take effect like in FutureTask. **Fix:** provide a proper cancellation protocol with the underlying service or client.

### Mistake 13: Cancelling a child and thinking parent and siblings auto-cancel

Cancelling a child does not propagate back up the graph. **Fix:** manage ownership and avoid cancelling shared sources when one branch gives up.

### Mistake 14: Using `orTimeout` on a shared future while forgetting it mutates that future

Affects every branch waiting on that future. **Fix:** design timeouts at appropriate boundaries, avoiding applying them to unowned shared upstreams.

### Mistake 15: Leaving fan-out and queues unbounded

Creating thousands of concurrent requests can cause rate limiting or exhaust threads/connections/memory. **Fix:** bound concurrency, batch work, and enforce backpressure at the source system.

### Mistake 16: Ignoring the stage returned from `thenAccept`

If the callback fails, the error sits on the returned dependent that the caller discarded. **Fix:** keep/return/observe stages holding important actions.

### Mistake 17: Using shared mutable objects across multiple branches

Can cause races and inconsistent state. **Fix:** immutable values, snapshots, synchronization, or appropriate concurrent collections.

### Mistake 18: Defining a self-waiting cycle

A stage waiting for its own result may never complete. **Fix:** design an acyclic graph, avoiding self-referential future captures and joins inside callbacks.

### Mistake 19: Using unbounded retries

`exceptionallyCompose` enables async recovery but does not provide retry policies, delays/backoff, or idempotency. **Fix:** cap retry counts, set an overall deadline, and control side effects.

### Mistake 20: Assuming CompletableFuture automatically closes network/file connections

The graph only manages completion. **Fix:** resources must be closed by the component owning them across success, error, timeout, and cancellation paths.

## 21. Exercises with Answers

**Exercise 1.** How do `thenApply` and `thenCompose` differ when the function returns a new future?

**Answer:** `thenApply` returns `CompletionStage<CompletionStage<U>>`; `thenCompose` flattens it into `CompletionStage<U>`.

**Exercise 2.** Need to load user first and then load orders by user ID. Choose `thenApply` or `thenCompose`?

**Answer:** `thenCompose`, because loadOrders returns a new stage and only starts once the user is available.

**Exercise 3.** Once the user is known, the profile and theme calls are independent. Chain two `thenCompose` calls sequentially or create two branches and `thenCombine`?

**Answer:** Create two branches from the same user upstream and use `thenCombine`, since the calls do not depend on each other. It allows overlap when the executor/I/O supports it.

**Exercise 4.** When does `thenCombine` execute its BiFunction?

**Answer:** When both upstreams complete **normally** and both values are available. It does not mandate which branch must finish first.

**Exercise 5.** What does `CompletableFuture.allOf(a,b)` return? Does it automatically create a List of results?

**Answer:** `CompletableFuture<Void>`. It does not automatically collect a List. Data can be collected from the constituent futures after the barrier succeeds.

**Exercise 6.** `anyOf` takes two futures, one failing immediately and one succeeding later. Is it guaranteed to return the successful result?

**Answer:** No. `anyOf` completes with whichever future completes first, which may be exceptional. If first-success is needed, design a custom policy-based mechanism.

**Exercise 7.** Why does `thenApplyAsync(fn)` not guarantee the callback uses the application's executor?

**Answer:** It uses the default async facility determined by the implementation. Pass `thenApplyAsync(fn, executor)` to request a specific executor.

**Exercise 8.** When an upstream fails, is `thenApply` invoked?

**Answer:** No. Callbacks requiring success do not run; the dependent completes exceptionally unless recovered later.

**Exercise 9.** How do `exceptionally` and `whenComplete` differ?

**Answer:** `exceptionally` returns a fallback result on error, whereas `whenComplete` observes and typically preserves the error for the new stage.

**Exercise 10.** In `handle((value,error)->...)`, does `value==null` always mean failure?

**Answer:** No. A normal stage can still return null. Check `error != null` to detect exceptional completion.

**Exercise 11.** When is `exceptionallyCompose` appropriate?

**Answer:** When fallback/recovery produces a new `CompletionStage<T>`, such as calling an asynchronous backup service. This method is supported since Java 12+.

**Exercise 12.** If `child` is cancelled, do `parent` and `sibling` automatically cancel?

**Answer:** Not by default. Cancelling a dependent does not propagate upstream. A separate ownership/cancellation mechanism is needed.

**Exercise 13.** Does `orTimeout` return an independent new future or mutate the current future?

**Answer:** On CompletableFuture, it returns **that same future** and may complete it exceptionally upon timeout; it does not automatically cancel the underlying task.

**Exercise 14.** Why should you avoid putting `join` inside a callback running on a single-threaded pool?

**Answer:** The child task may be waiting on that very blocked thread to run, leading to deadlock. Use composition instead of blocking.

**Exercise 15.** When two stages both fail and are joined with `thenCombine`, can you rely on which error wins?

**Answer:** You should not. The contract allows exceptional completion corresponding to either cause when both fail; collect error details from each source if full auditing is needed.

**Exercise 16.** A stage completes normally with `null`. What does `whenComplete` receive?

**Answer:** `value=null` and `error=null`. A null result is distinct from an error.

**Exercise 17.** Why is a fan-out graph not considered backpressure?

**Answer:** Because wiring dependencies does not automatically cap the number of I/O tasks, queues, connections, or triggered requests. The system must enforce limits separately.

**Exercise 18.** Can `thenApply` be called on an already-completed CompletionStage?

**Answer:** Yes. The continuation may run immediately or be executed per implementation policy; never assume it always waits for another thread.

## 22. Production Readiness Checklist

- [ ] Identify which stages genuinely have data dependencies on which; avoid turning independent branches into sequential chains.
- [ ] Use `thenApply` when the callback returns a **value**, and `thenCompose` when it returns **another stage**.
- [ ] Use `thenCombine` for two required results; `allOf` for multiple CompletableFutures and collect data after the barrier.
- [ ] Only use `applyToEither`/`anyOf` when branch selection and exceptional completion policies are understood.
- [ ] Choose executors and non-async/Async based on workload without assuming a specific thread.
- [ ] Never call blocking `join/get` inside callbacks, especially on small executors.
- [ ] Distinguish the `CompletionStage` interface from the `CompletableFuture` implementation; do not confuse completion/cancellation authority.
- [ ] Never discard stages returned from callbacks with important side effects.
- [ ] Design logging, exceptional completion, fallbacks, and error propagation policies per branch.
- [ ] Only use `whenComplete` for observation/cleanup, and `exceptionally`/`handle` for recovery when policy permits.
- [ ] For async fallbacks, use `exceptionallyCompose` or a controlled equivalent flow.
- [ ] Remember `cancel(true)` does not guarantee interrupting a CompletableFuture's underlying task.
- [ ] Place timeouts at sensible boundaries, knowing `orTimeout` mutates the CompletableFuture itself.
- [ ] Have explicit policies for retries, idempotency, rate limits, backpressure, pool sizing, and shutdown.
- [ ] Ensure mutable values shared across branches are thread-safe or use immutable snapshots.
- [ ] Unit tests use CompletableFutures that can be completed deterministically without relying on sleeps or thread races.
- [ ] Final output is verified at the proper boundary, without relying on branch log print order.
- [ ] All information in the article uses supported APIs; programs compile with Java 17+.

## Official References (Current APIs)

1. [Oracle Java SE 25 — CompletionStage: contract, thenApply, thenCompose, thenCombine, applyToEither, handle, whenComplete, and exceptionallyCompose](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionStage.html)
2. [Oracle Java SE 25 — CompletableFuture: supplyAsync, allOf, anyOf, failedFuture, join, cancellation, orTimeout, and completeOnTimeout](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
3. [Oracle Java SE 25 — Executor and task execution policies](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html)
4. [Oracle Java SE 25 — ExecutorService: shutdown, awaitTermination, and lifecycle management](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
5. [Oracle Java SE 25 — CompletionException: errors on stage completion](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionException.html)
6. [Oracle Java SE 25 — Future: get and cancellation semantics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
7. [Oracle Java SE 25 — TimeUnit: time units for timeouts](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)

**Key takeaway:** `CompletionStage` is not merely “running async,” but **a way to express completion conditions and data dependencies** in a workflow. Choose `thenCompose` for steps requiring a child stage, `thenCombine` for two concurrent branches, `allOf` for multiple futures, and place error handling, cancellation, timeouts, and Executors at the proper boundaries. A well-structured graph both expresses business logic clearly and avoids unnecessary blocking—but it does not by itself guarantee non-blocking I/O, scheduling order, underlying cancellation, or resource bounds.
