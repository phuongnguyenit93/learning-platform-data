# Choosing Between Callbacks, CompletableFuture, and Virtual Threads in Java 27

In a Java application, an operation may need to make an HTTP call, read from a database, fetch configuration, or await a response from an external system. There are several ways to structure this work: passing a **callback** to be invoked when the result arrives, returning a **`CompletableFuture<T>`** to compose processing steps, or writing **sequential blocking code inside a virtual thread** to express a task in natural control-flow order.

All three approaches remain useful and supported in **Java 27**. There is no rule that "all callbacks are obsolete," "everything must be a future," or "virtual threads replace all asynchronous APIs." The right choice depends on the **source API style, workflow shape, cancellation needs, lifecycle management capability, and resource limits**.

This lesson belongs to the **Asynchronous Tasks** chapter of the **Java 27 and Related Knowledge** module. Its contents rely only on current, stable Java APIs; any preview APIs mentioned are clearly distinguished from the standard solutions used in examples.

## 1. First, distinguish asynchronous from parallel

**Asynchronous** describes how a caller does not necessarily wait for completion right at the call line. **Concurrency** describes multiple tasks making progress within overlapping time intervals. **Parallelism** refers to multiple tasks literally executing at the exact same instant on compute resources.

A call can be asynchronous without increasing CPU compute capacity. Conversely, blocking code inside separate virtual threads can still yield high task concurrency.

Three structural shapes:

```text
Callback:
    start operation ─────► receive callback after completion
                           └─► process result

CompletableFuture:
    stage A ──► thenApply B ──► thenCompose C
           └────────► result/exception in CompletionStage

Virtual thread:
    task:
       fetch profile (may block on I/O)
       fetch permissions (may block on I/O)
       build result
    entire task runs in one virtual Thread
```

The real question is not "which approach is more asynchronous," but **where waiting occurs, who holds state and results, and who is responsible for terminating or cancelling related work**.

## 2. Quick comparison table

| Criterion | Callback | `CompletableFuture` | Virtual thread |
| --- | --- | --- | --- |
| Common interface | `start(input, callback)` | `CompletableFuture<T>` / `CompletionStage<T>` | Ordinary function running in `Thread` or `ExecutorService` |
| Result | Passed to callback method | Held inside future, read/combined via stages | Returned directly from `Callable<T>` or via `Future<T>` |
| Caller code | Registers success/failure handlers | `thenApply`, `thenCompose`, `thenCombine`, `handle`... | Normal imperative sequence, `try/catch/finally` |
| Multi-task coordination | Custom orchestration or libraries needed | Built-in stage combinators | Can `submit` multiple tasks then `Future.get()` |
| Exceptions | Error callback or custom contract | Exceptional completion | Direct exceptions inside task; `ExecutionException` via `Future.get()` |
| Caller thread waiting | Not required | Not required until `join/get` | Calling thread may wait; on virtual threads, blocking I/O typically scales well |
| Cancellation | Depends on callback API | Cancels future state; does not automatically interrupt source work | Interrupt request via `Thread.interrupt`/`Future.cancel(true)` |
| Execution context | API decides where callback runs | Stage method and executor decide | Runs inside the virtual thread itself |
| Best suited for | Event sources / callback-only APIs | Pipelines, composition, fan-out/fan-in | Many independent blocking I/O tasks, readable sequential code |
| Risks | Deeply nested callbacks, single/multi invocation bugs, callback thread misuse | Complex graphs, default executor, non-propagating cancellation | Unbounded task creation, timeouts, downstream overload |

**Note:** the "Virtual thread" column describes a **task execution model**; the other two columns primarily describe **mechanisms for representing and receiving results**. They do not sit strictly at the same abstraction layer: a `CompletableFuture` can still execute via a virtual-thread executor.

## 3. Callback: handing results to a function called later

Callbacks frequently appear in event-driven I/O libraries, UI APIs, event loops, drivers, or older integrations that do not yet return `CompletionStage`.

An API might be designed as:

```java
interface ResultCallback<T> {
    void completed(T result);
    void failed(Throwable error);
}

interface UserGateway {
    void findUser(String id, ResultCallback<String> callback);
}
```

Caller:

```java
gateway.findUser("u1", new ResultCallback<>() {
    @Override
    public void completed(String user) {
        System.out.println("Found: " + user);
    }

    @Override
    public void failed(Throwable error) {
        System.err.println("Not found: " + error.getMessage());
    }
});
```

Calling `findUser` **may return before the callback executes**, though this **cannot be inferred from the method signature alone**. Some APIs are permitted to invoke callbacks synchronously on the calling thread. Always check the concrete contract for **when, on which thread, how many times, and in what state** callbacks are invoked.

### 3.1. What should a well-contracted callback clarify?

For an API reporting **a single final result**, specify:

1. Is the callback invoked **exactly once**, or can it fire multiple times?
2. If the operation fails, does it invoke `failed`, throw synchronously from `start`, or both depending on failure mode?
3. Does the callback run on an **I/O/event-loop thread, thread-pool thread, virtual thread, or caller thread**?
4. Can the callback run **before the registration call returns**?
5. What happens if the callback itself throws an exception?
6. Is cancellation supported? Does it cancel only the callback or the **underlying I/O**?
7. After cancellation, can a late callback still arrive?
8. Is callback ordering guaranteed across multiple requests?

Example of how **not** to handle it:

```java
// Wrong intent: an exception thrown by completed() gets treated as an operation failure.
// try {
//     Result result = performWork();
//     callback.completed(result);
// } catch (Exception e) {
//     callback.failed(e);
// }
```

If `completed` throws, the code above could call `failed` after `completed`, violating a single-outcome contract. Separate **computing the result** from **notifying the callback**, and handle consumer exceptions under a separate policy.

### 3.2. Nested callbacks and tangled error management

```java
// Pseudocode: methods below represent external callback APIs.
findUser("u1", user -> {
    findOrders(user, orders -> {
        calculateTotal(orders, total -> {
            sendNotification(user, total);
        });
    });
});
```

Deep nesting makes error handling, timeouts, whole-chain cancellation, and combining independent branches hard to follow. That does not mean callbacks are always bad: for **unbounded event streams** (UI events, message streams), callbacks/listeners may remain natural.

For work producing **one final result**, adapting callbacks into `CompletionStage` can express task chains more cleanly.

## 4. CompletableFuture: a single result and dependent steps

`java.util.concurrent.CompletableFuture<T>` implements both `Future<T>` and `CompletionStage<T>`. It represents a result that can be:

- Incomplete.
- Completed normally with a value `T` (which may be `null` per contract).
- Completed exceptionally with an exception or due to cancellation.

An example:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> user =
        CompletableFuture.supplyAsync(() -> "Lan");

CompletableFuture<String> greeting =
        user.thenApply(name -> "Hello, " + name);

System.out.println(greeting.join()); // Hello, Lan
```

`supplyAsync` starts an asynchronous task to supply a value. `thenApply` creates a **dependent stage** that executes when the prior stage completes normally; `join()` awaits the result and may block the caller.

Unlike hand-rolled callbacks, `CompletionStage` provides standard **transformation, chaining, combination, and error-handling** operators. However, it does not automatically provide timeouts for underlying I/O, guarantee automatic chain cancellation, or decide backpressure architecture for the application.

## 5. Three key CompletableFuture combinators

### 5.1. `thenApply`: transform a stage's value

```java
CompletableFuture<Integer> length =
        CompletableFuture.completedFuture("Java 27")
                .thenApply(String::length);

System.out.println(length.join()); // 7
```

The `String -> Integer` function transforms an existing value into a new value. If the source stage completes exceptionally, the transformation does not run and the error propagates to the dependent stage under exceptional completion rules.

### 5.2. `thenCompose`: when the next step also returns a CompletionStage

Suppose a profile lookup returns a future, and a subsequent permission lookup also returns a future:

```java
import java.util.concurrent.CompletableFuture;

static CompletableFuture<String> findUser(String id) {
    return CompletableFuture.completedFuture("user-" + id);
}

static CompletableFuture<String> findRole(String user) {
    return CompletableFuture.completedFuture("reader");
}

CompletableFuture<String> role =
        findUser("u1").thenCompose(user -> findRole(user));

System.out.println(role.join()); // reader
```

Using `thenApply(user -> findRole(user))` would produce `CompletableFuture<CompletableFuture<String>>`, a nested future. `thenCompose` **flattens** the outcome: `T -> CompletionStage<U>` becomes a single stage of `U`.

**Rule of thumb:** `thenApply` for `T -> U`, `thenCompose` for `T -> CompletionStage<U>`.

### 5.3. `thenCombine`: combine two independent tasks

```java
CompletableFuture<String> profile =
        CompletableFuture.completedFuture("Lan");

CompletableFuture<String> permissions =
        CompletableFuture.completedFuture("reader");

CompletableFuture<String> summary =
        profile.thenCombine(permissions,
                (name, roleName) -> name + " (" + roleName + ")");

System.out.println(summary.join()); // Lan (reader)
```

`thenCombine` runs the combiner only when **both stages complete normally**. When launched separately and independently, both can progress concurrently.

However, `thenCombine` **does not start** the two tasks itself: in the `completedFuture` example, data is already ready. To create two real concurrent tasks, use async source APIs or `supplyAsync` with an appropriate executor.

## 6. `allOf`, `anyOf`, and task-management limits

`CompletableFuture.allOf(a, b, ...)` creates a future completing when all inputs complete (or completing exceptionally per contract). It **does not directly return a list of results**; callers read each individual future afterward.

```java
var a = CompletableFuture.completedFuture(10);
var b = CompletableFuture.completedFuture(20);

CompletableFuture<Void> all = CompletableFuture.allOf(a, b);
all.join();

int sum = a.join() + b.join();
System.out.println(sum); // 30
```

`CompletableFuture.anyOf(a, b, ...)` creates a future completing with **whichever input stage completes first**, whether success or failure. Its return type is `CompletableFuture<Object>` under standard signatures, requiring careful type handling.

Two cautions:

- `anyOf` does not mean **"wait for the first successful result"**; an earlier failing future can cause the combined future to fail.
- Completion of `allOf`/`anyOf` **does not automatically cancel sibling tasks**. If you pick a winner and want to stop losers, the application must implement real cancellation management.

When multiple tasks share a parent–child lifecycle requiring scoped failure handling and cancellation, evaluate lifecycle ownership before spawning numerous unowned futures.

## 7. Which thread/executor do tasks run on?

This is one of the decisive factors between `CompletableFuture` and virtual threads.

`CompletableFuture` Javadoc distinguishes:

- Methods **without the `Async` suffix** such as `thenApply` may execute actions on the thread completing the preceding future or another thread participating in completion. **Never assume they always run on the callback-registering thread or a specific special thread.**
- `...Async` methods **without an `Executor`** normally use `ForkJoinPool.commonPool()` as `CompletableFuture`'s default async executor, with fallback rules if the common pool does not meet minimum parallelism.
- `...Async(..., executor)` overloads use the application-supplied executor, enabling explicit control over resources and execution placement.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.CompletableFuture;

try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
    CompletableFuture<String> message =
            CompletableFuture.supplyAsync(() -> "java", executor)
                    .thenApply(String::toUpperCase)
                    .thenApplyAsync(s -> s + " 27", executor);

    System.out.println(message.join()); // JAVA 27
}
```

Avoid casually placing long blocking I/O operations onto `ForkJoinPool.commonPool()`. That shared pool serves other JVM tasks and is not a dedicated pool for network or database waits.

If you truly want `CompletableFuture` for **composition** while underlying tasks use blocking APIs, supply a suitable executor, including a virtual-thread-per-task executor. Yet if the workflow is already a **readable sequential chain of blocking calls**, using a virtual thread with sequential code is often simpler.

### 7.1. Choosing Async vs. non-Async is not simply "faster"

```java
CompletableFuture<String> result = getProfileAsync()
        .thenApply(Profile::displayName)
        .thenApplyAsync(name -> expensiveTransform(name), cpuExecutor);
```

This snippet is **architectural illustration** (assuming `Profile`, `getProfileAsync()`, and `cpuExecutor` exist in the project). `thenApply` suits tiny transformations; `thenApplyAsync(..., cpuExecutor)` expresses the intent to run heavier computation on a CPU-sized executor.

Do not turn **every** stage into `...Async`: executor hops add scheduling overhead and complexity, while net benefit depends on the workload.

## 8. Error handling in CompletableFuture

With `CompletableFuture`, errors can be observed without attaching separate error callbacks at every single step:

| API | When to use | Outcome |
| --- | --- | --- |
| `exceptionally(error -> fallback)` | Want a fallback on error | Stage with normal value if handler recovers |
| `handle((value, error) -> ...)` | Need to inspect both result and exception | Stage that may change type or value |
| `whenComplete((value, error) -> ...)` | Logging/cleanup upon completion | Normally preserves original result or error if action succeeds |
| `get()` | Wait using checked exceptions | Throws `ExecutionException` when processing fails |
| `join()` | Wait using unchecked wrappers | Throws `CompletionException` on applicable failures |

Recovery example:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> greeting =
        CompletableFuture.<String>failedFuture(
                new IllegalStateException("Backend unavailable"))
                .exceptionally(error -> "(under maintenance)");

System.out.println(greeting.join()); // (under maintenance)
```

Example keeping success/failure branches distinct:

```java
CompletableFuture<String> display =
        CompletableFuture.completedFuture("Lan")
                .handle((name, error) ->
                        error == null ? "Hello " + name : "(error)");
```

**Do not swallow every exception with `exceptionally(e -> null)`** just to make the flow look "successful": doing so easily turns infrastructure errors into apparent missing data. Decide error policies per business domain while preserving or logging important root causes.

### 8.1. `get()` vs. `join()`

```java
var failed = CompletableFuture.<String>failedFuture(
        new IllegalArgumentException("Invalid input"));
```

- `failed.get()` throws `ExecutionException` (checked), exposing `getCause()`.
- `failed.join()` throws `CompletionException` (unchecked), exposing `getCause()`.
- Both `get` and `join` **can block** if the future is not yet complete.
- On cancellation, `CancellationException` may be thrown depending on the completion path.

Choose `get` when a checked-exception contract is desired; choose `join` in layers suited to unchecked exceptions. Never call `join` inside callbacks or event-loop threads sensitive to blocking if the future may still be incomplete.

## 9. Timeouts do not cancel the underlying task

`CompletableFuture` supports:

```java
CompletableFuture<String> request = fetchAsync();

request.orTimeout(500, java.util.concurrent.TimeUnit.MILLISECONDS);
```

`orTimeout` completes **that `CompletableFuture` itself** exceptionally with `TimeoutException` if it is not done by the deadline. It **does not guarantee interrupting the HTTP request, transaction, or thread** performing the underlying work.

Another option:

```java
request.completeOnTimeout(
        "fallback value", 500, java.util.concurrent.TimeUnit.MILLISECONDS);
```

`completeOnTimeout` also mutates the target future itself: it completes normally with the fallback if still incomplete at the deadline, **rather than merely returning a deadline-bounded copy**.

If multiple parties share one future, attaching a timeout to it affects everyone awaiting it. Define future ownership and deadline responsibility clearly.

### 9.1. `CompletableFuture.cancel(true)` differs from executor `Future.cancel(true)`

This is a major distinction:

- For `CompletableFuture`, `cancel(true)` is implemented as **exceptional completion**. Per Javadoc, the `mayInterruptIfRunning` argument **has no effect**, because interruption is not used to control CF processing.
- For a `Future` returned by `ExecutorService.submit`, `cancel(true)` may **attempt to interrupt the thread** running the task if supported by the implementation.

Example:

```java
// CF marks the result as cancelled,
// but does not guarantee interrupting the underlying I/O task.
CompletableFuture<String> cf = new CompletableFuture<>();
cf.cancel(true);
System.out.println(cf.isCancelled()); // true
```

In real integrations, cancelling **actual I/O** requires using the HTTP client/driver's cancellation API or holding a handle/`Future` to the executing task. With a virtual-thread-per-task executor, `Future.cancel(true)` is a mechanism to **request** the thread to stop, yet it still relies on code responding to interruption rather than forcibly killing it instantaneously.

### 9.2. Timing out a virtual-thread task

```java
import java.util.concurrent.*;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    Future<String> task = executor.submit(() -> {
        Thread.sleep(10_000);
        return "done";
    });

    try {
        System.out.println(task.get(100, TimeUnit.MILLISECONDS));
    } catch (TimeoutException timeout) {
        task.cancel(true);
        System.out.println("Cancellation requested");
    }
}
```

Here `get(100, ...)` limits only **the caller's wait time**; `cancel(true)` is a separate step trying to stop the task. `ExecutorService.close()` at scope exit waits for tasks per its shutdown contract, so active timeout and cleanup design remains essential.

## 10. Virtual threads: keeping blocking code sequential

With traditional blocking Java APIs, code is often clearest when one request is written as a single sequential flow:

```java
static OrderSummary loadSummary(String orderId) throws Exception {
    Order order = orderRepository.load(orderId);       // Blocking I/O
    Customer customer = customerGateway.load(order.customerId()); // Blocking I/O
    return summarize(order, customer);
}
```

This snippet is **architectural illustration**; the classes and components must be implemented in the application.

When run inside a virtual thread, the thread can wait on I/O while the runtime **typically** unmounts and frees the carrier platform thread for supported blocking operations. Code still uses standard `try/catch/finally`, clear stack traces, and normal debugger control flow.

Creating a virtual thread directly:

```java
Thread task = Thread.ofVirtual().start(() -> {
    System.out.println("virtual=" + Thread.currentThread().isVirtual());
});

task.join();
```

When handling many requests, commonly use:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    var first = executor.submit(() -> "response-A");
    var second = executor.submit(() -> "response-B");

    System.out.println(first.get() + ", " + second.get());
}
```

Output:

```text
response-A, response-B
```

**One virtual thread per task is not a virtual-thread pool.** This executor spawns a fresh virtual thread for every accepted task instead of reusing a fixed group of virtual-thread workers.

Virtual threads excel when there are many independent tasks mostly **waiting on I/O**. They **do not speed up single-task CPU computations**. If CPU is the bottleneck, measure and bound CPU parallelism or adopt compute-appropriate designs.

## 11. When to choose virtual threads over CompletableFuture chains

Suppose the business flow is:

1. Look up user profile.
2. Look up account status.
3. Check permissions and build response.
4. Write an audit record whether succeeded or failed.

If the underlying calls are **blocking APIs** and steps depend on one another, virtual threads express this naturally:

```java
static Response processRequest(String userId) {
    try {
        User user = userRepository.get(userId);
        Account account = accountRepository.get(user.accountId());
        return buildResponse(user, account);
    } finally {
        auditRequest(userId);
    }
}
```

This is pseudocode using business components. Running it inside a virtual-thread task allows **sequential code** and `finally` without splitting the logic across many callback stages.

If data sources already return non-blocking **`CompletionStage`s**, do not spawn a virtual thread solely to call `join()` mechanically on each result. `thenCompose`/`thenCombine` preserve non-blocking composition directly.

For two **independent** requests, execute them concurrently using a virtual-thread executor:

```java
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {

    var profile = executor.submit(() -> loadProfile());
    var settings = executor.submit(() -> loadSettings());

    var view = combine(profile.get(), settings.get());
}
```

This too is illustrative code needing matching business methods. Note that **both tasks are submitted before** calling `get()`; submitting one and waiting before submitting the second loses I/O overlap.

## 12. When is CompletableFuture better than a virtual-thread workflow?

`CompletableFuture` is usually a strong fit when:

- An HTTP client or event-driven library already exposes `CompletionStage<T>`.
- You need a transformation **pipeline**: `thenApply`, `thenCompose`.
- You need **fan-out/fan-in** over tasks and combining results: `thenCombine`, `allOf`.
- You want to return a handle allowing callers to **attach continuations** without blocking.
- You work inside a non-blocking framework with strict rules around event loops and callback threads.
- Spawning extra threads just to bridge an already-async API adds no value.

Virtual threads fit well when:

- Existing APIs use blocking JDBC, blocking HTTP clients, or sequential I/O reads/writes.
- Each request has a clear control flow with multiple business steps and cleanup.
- Direct call-stack traces and `try/catch/finally` are desirable.
- Many independent I/O tasks exist and familiar blocking APIs are preferred.

**This is not an absolute speed contest.** Choose according to real APIs and measure on real workloads. A style with fewer lines may win on maintainability without necessarily winning on raw throughput.

## 13. Bridging callbacks to CompletableFuture when composition is needed

If an external library **only** offers a single-result callback, you can build an adapter:

```java
import java.util.concurrent.CompletableFuture;

static CompletableFuture<String> findUserFuture(
        String id, UserGateway gateway) {

    CompletableFuture<String> result = new CompletableFuture<>();

    try {
        gateway.findUser(id, new ResultCallback<>() {
            @Override
            public void completed(String user) {
                result.complete(user);
            }

            @Override
            public void failed(Throwable error) {
                result.completeExceptionally(error);
            }
        });
    } catch (RuntimeException error) {
        result.completeExceptionally(error);
    }

    return result;
}
```

`UserGateway` and `ResultCallback` are the illustrative interfaces from section 3.

Benefits of the adapter:

- Callers can use `thenApply`/`thenCompose`/`handle` without writing nested callbacks.
- `CompletableFuture.complete(...)` or `completeExceptionally(...)` succeeds **only once**; extra completions do not overwrite the initial outcome.
- Exceptions thrown **synchronously by the registration call** also translate into failure outcomes if the contract allows.

Important limitations:

1. The adapter only guards the future's completion state; it **does not fix** a callback API that invokes callbacks twice or leaks resources.
2. How exceptions thrown by **the callback body inside an SDK** are handled depends on the SDK's contract.
3. `result.cancel(true)` **does not automatically call** the SDK's request cancellation mechanism. If the API provides a `cancelHandle`, the adapter must bridge cancellation explicitly with proper ownership.
4. If an API emits a stream of multiple events, do not force it into a single `CompletableFuture<T>`: a future represents **one completion**, not a stream.

## 14. Combining CompletableFuture with a virtual-thread executor

Sometimes you want a public API returning `CompletableFuture` for caller composition while the implementation relies on blocking libraries.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService blockingExecutor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    CompletableFuture<String> result =
            CompletableFuture.supplyAsync(() -> "user-27", blockingExecutor)
                    .thenApply(String::toUpperCase);

    System.out.println(result.join()); // USER-27
}
```

This is **valid**: `CompletableFuture` is the **result/composition model**, while virtual threads are the **execution mechanism** for the `Supplier`.

Still, two things need control:

- Closing the executor **before** dependent async tasks are submitted fails; the application must manage executor lifetime.
- `CompletableFuture.cancel(true)` **does not automatically interrupt the virtual thread** running `supplyAsync`. If genuine cancellation is needed, retain a handle to the task (or use an appropriate task-management API) rather than cancelling only the wrapper.

Avoid wrapping simple blocking calls in elaborate CF chains just to look "modern." If callers need no composition and control flow is straightforward, submitting a `Callable<T>` to a virtual-thread executor involves fewer state layers.

## 15. Parent–child lifecycles and cancelling related tasks

A request may start two concurrent tasks. If one fails, you may want to **cancel the sibling task** so work does not outlive the client or deadline.

Snippet with `Future`:

```java
import java.util.concurrent.*;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    Future<String> user = executor.submit(() -> fetchUser());
    Future<String> role = executor.submit(() -> fetchRole());

    try {
        String response = user.get() + "/" + role.get();
        System.out.println(response);
    } catch (InterruptedException error) {
        user.cancel(true);
        role.cancel(true);
        Thread.currentThread().interrupt();
        throw error;
    } catch (ExecutionException error) {
        user.cancel(true);
        role.cancel(true);
        throw error;
    }
}
```

The example requires implementing `fetchUser` and `fetchRole`; production code must also account for timeouts, failure causes, and cleanup. This snippet shows that **the coordinator is responsible for cancelling sibling tasks**—it does not happen automatically simply from having two `Future`s.

**Caveat:** if the thread calling `get()` is interrupted, restoring the interrupt flag helps satisfy higher-level contracts, yet `ExecutorService.close()` in the same scope also reacts to interruption during shutdown/awaiting. Lifecycle policies must be designed at the application level.

### 15.1. Structured concurrency and API status

Modern JDKs pursue **structured concurrency**: grouping child tasks inside an explicit scope to manage fail-fast behavior, cancellation, and observability consistently. However, across recent JDK releases, structured concurrency APIs have been progressing through **preview rounds**, so a preview API should not be presented as a stable default Java 27 API without confirming the target release's official status.

This lesson builds on `ExecutorService`/`Future` and `CompletableFuture`—stable standard APIs. Projects wishing to adopt structured concurrency should check the JEP and documentation for the **exact JDK version deployed**, enable preview flags as required, and accept potential API evolution.

## 16. Thread-local, request context, and continuations

Moving from sequential calls to callbacks or futures changes not only how results are obtained, but also **which thread may execute your logic**.

Example:

```java
static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();
```

If you set `REQUEST_ID` on an HTTP-handling thread and register a callback, you cannot assume the callback runs on the **same Thread** or sees that local value. Similarly:

- `thenApply` may run on the thread completing the preceding stage, not necessarily the registering thread.
- `thenApplyAsync` uses its target executor.
- Each virtual thread has its **own thread-local values**; the carrier platform thread is not where request context for virtual threads lives.
- `InheritableThreadLocal` follows thread-creation inheritance rules; it is not a general solution for cross-executor continuations.

A safe and explicit way to carry correlation IDs is **passing context explicitly**:

```java
record RequestContext(String requestId, String tenantId) {}

static String decorate(String result, RequestContext context) {
    return context.requestId() + ": " + result;
}
```

Caller:

```java
RequestContext context = new RequestContext("req-27", "tenant-a");

CompletableFuture<String> labeled =
        CompletableFuture.completedFuture("OK")
                .thenApply(result -> decorate(result, context));
```

The context is a captured value, independent of whichever thread executes the stage. For security or transaction context, follow your framework's propagation policy rather than relying on thread names, carriers, or the CF having been created during the same HTTP request.

**Note:** capturing a mutable object does not make that object thread-safe. If callbacks or stages mutate shared state, proper synchronization or immutable design is still required.

## 17. Backpressure: no model creates infinite resources

Suppose an application receives 50,000 requests while the database has only 30 connections:

- Callbacks can pile up tens of thousands of **pending callbacks**.
- CF can pile up tens of thousands of **uncompleted stages**.
- A virtual-thread executor can spawn tens of thousands of waiting **virtual threads**.

All three still retain data, state, timeouts, or other resources. They differ only in how pending work is represented.

One way to guard a resource access point is with `Semaphore`:

```java
import java.util.concurrent.Semaphore;

Semaphore permits = new Semaphore(30);

String query(String key) throws InterruptedException {
    permits.acquire();
    try {
        return runQuery(key);
    } finally {
        permits.release();
    }
}
```

This is pseudocode inside a class with an appropriate `runQuery`. `Semaphore` limits how many tasks **actually enter the query region**, not how many tasks or futures have been created and queued on permits. Under very high load, combine this with **admission control**, bounded queues, rate limits, and ingress rejection policies.

**Do not pool virtual threads to limit database connections.** Bound the actual resource being protected. With CF, likewise never dump all blocking calls into the common pool expecting it to throttle downstream load.

## 18. A practical process for choosing a model

Walk through these questions:

1. **What does the source API return?** If it already returns `CompletionStage<T>`, continuing with CF composition is usually natural. If it only exposes callbacks, consider staying with callbacks or adapting to CF.
2. **Is the source blocking I/O?** If yes and high concurrency is required, virtual threads are a strong candidate.
3. **Is it one final result or a multi-event stream?** Callbacks/listeners or `Flow.Publisher` fit streams better than a single CF.
4. **Are steps dependent or independent?** Dependent: sequential code in a virtual thread or `thenCompose`. Independent: launch together then `thenCombine`/`allOf` or multiple `Future`s.
5. **Who needs the result?** Caller continues without waiting: CF. Caller processes within the request flow: blocking code on a virtual thread can be clearer.
6. **Is real timeout/cancellation needed?** Distinguish cancelling result state from cancelling underlying computation/I/O.
7. **Must context span multiple threads?** Pass explicitly or use a defined propagation mechanism.
8. **Is the task CPU-bound or I/O-bound?** Virtual threads suit I/O waits; CPU-bound work needs proper parallelism bounds.
9. **Is there risk of submitting too much work?** Enforce ingress/downstream limits and monitor resources.
10. **Must a group of tasks share a single lifetime?** Design ownership, cleanup, and sibling cancellation.
11. **Is it measurable?** Benchmark on real workloads: latency, throughput, connections, heap, CPU, scheduler overhead.
12. **Which style is easier for the team to maintain?** Clear contracts and testability matter more than packing code with async syntax.

### 18.1. Short decision table

| Scenario | Consider first | Reason |
| --- | --- | --- |
| SDK offers only single-result callbacks | Callback, or bridge to CF | Avoids rewriting the SDK |
| API already returns `CompletionStage<T>` | `CompletableFuture`/`CompletionStage` | Non-blocking stage composition |
| Dependent chain of blocking JDBC calls | Virtual thread | Easy `try/catch/finally` |
| Two independent async APIs to combine | `thenCombine`/`allOf` | Stage-level fan-out/fan-in |
| Two independent blocking I/O calls to combine | Virtual-thread executor + `Future` | Submit both then await results |
| Continuous stream of events | Callback/listener or `Flow.Publisher` | Single CF does not represent a stream |
| Heavy CPU computation | CPU-bounded executor/parallelism | Virtual threads do not speed up CPU |
| Task must be interrupted on timeout | `Future.cancel(true)` with interruptible source | `CF.cancel(true)` does not interrupt underlying task |
| Need composable public API over blocking impl | CF with suitable executor or adapter | Both models can work together |
| Need fail-fast and scoped child-task management | Explicit lifecycle model; consider structured concurrency if acceptable in target JDK | Prevents orphan tasks |

## 19. Complete Java 27 program: the same business task three ways

The example below uses the **same name-and-permission lookup task** to demonstrate:

- Callback delivering a single result.
- CF combining two results.
- Virtual-thread executor running two `Callable`s and awaiting `Future`s.

This is an **in-memory simulation**, not an I/O benchmark or load test; the code is intentionally brief and produces deterministic output.

Create `AsyncChoiceDemo.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class AsyncChoiceDemo {

    interface Callback<T> {
        void completed(T value);
        void failed(Throwable error);
    }

    static String userName(String id) {
        return "user-" + id;
    }

    static String role(String id) {
        return "reader";
    }

    static void findUser(
            String id, Executor executor, Callback<String> callback) {

        executor.execute(() -> {
            String result;
            try {
                if (id.isBlank()) {
                    throw new IllegalArgumentException("Empty ID");
                }
                result = userName(id);
            } catch (RuntimeException failure) {
                callback.failed(failure);
                return;
            }
            callback.completed(result);
        });
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            // Approach 1: callback, bridged to a future solely so main can await and print.
            CompletableFuture<String> fromCallback = new CompletableFuture<>();

            findUser("42", executor, new Callback<>() {
                @Override
                public void completed(String value) {
                    fromCallback.complete(value);
                }

                @Override
                public void failed(Throwable error) {
                    fromCallback.completeExceptionally(error);
                }
            });

            System.out.println("Callback: " + fromCallback.join());

            // Approach 2: create two independent futures and combine results.
            CompletableFuture<String> user =
                    CompletableFuture.supplyAsync(
                            () -> userName("42"), executor);

            CompletableFuture<String> permission =
                    CompletableFuture.supplyAsync(
                            () -> role("42"), executor);

            CompletableFuture<String> combined =
                    user.thenCombine(permission,
                            (name, p) -> name + "/" + p);

            System.out.println("CompletableFuture: " + combined.join());

            // Approach 3: each Callable runs in a virtual thread.
            Future<String> userTask =
                    executor.submit(() -> userName("42"));

            Future<String> roleTask =
                    executor.submit(() -> role("42"));

            System.out.println("Virtual thread: "
                    + userTask.get() + "/" + roleTask.get());
        }
    }
}
```

Compile and run with JDK 27 without preview flags:

```bash
javac -encoding UTF-8 AsyncChoiceDemo.java
java AsyncChoiceDemo
```

Output:

```text
Callback: user-42
CompletableFuture: user-42/reader
Virtual thread: user-42/reader
```

### 19.1. Meaning analysis rather than speed comparison

- Callback receives `result` via `completed(...)` without returning a handle in its initial signature. The demo uses `CompletableFuture` **only so `main` can await the callback result** for verification.
- CF uses `supplyAsync` and `thenCombine`. The `userName` and `role` calls **are independent**.
- Executor uses `submit` with two `Callable`s; `get()` is called only after both tasks are submitted.
- All tasks in the example share `newVirtualThreadPerTaskExecutor()`. Thus the demo **does not compare resource usage** of a real event-loop callback against CF on the common pool or a real virtual-thread workflow.
- `try-with-resources` manages executor lifecycle; leaving the block shuts down and awaits the executor per contract.

When replacing these dummy functions with real network/database APIs, add **timeouts, real cancellation, connection limits, retry policies, and tracing**. The sample code only demonstrates structural layout, not production readiness on its own.

## 20. Common implementation mistakes

| Mistake / assumption | Problem | Fix |
| --- | --- | --- |
| Assuming callbacks always run async on another thread | API may call synchronously or on unpredictable threads | Read the contract and guard against reentrancy |
| Wrapping `callback.completed` inside the failure `catch` | Can fire success then failure | Separate result computation from callback notification |
| Nesting callbacks deeply without error/cancel paths | Cleanup and error handling become brittle | Use a CF adapter or an explicit state machine |
| Using `thenApply` for `CompletableFuture<U>`-returning functions | Creates nested futures | Use `thenCompose` |
| Assuming `thenApply` runs on the registering thread | Not guaranteed | Use `...Async(..., executor)` when binding to an executor |
| Running long blocking I/O on the common pool | Contention with shared tasks | Choose an appropriate executor or virtual threads |
| Calling `join()` on an event-loop thread | Can stall the I/O driving thread | Use continuations or offload to a suitable context |
| Using `anyOf` expecting the first success | First failure can also win | Build a dedicated first-success winner policy |
| Attaching `orTimeout` to a shared future unaware it mutates state | Other callers are affected too | Clarify ownership/deadlines; use separate views when needed |
| Thinking `CF.cancel(true)` interrupts underlying task | Interrupt flag is ignored in CF | Use cancellation on the source task/I/O handle |
| Thinking `Future.get(timeout)` cancels execution | Only stops waiting | Trigger `cancel(true)` and I/O timeouts explicitly |
| Ignoring `Future`s or CF errors | Task failures can go unnoticed | Define who consumes exceptional completions |
| Pooling virtual threads to throttle DB | Limits the wrong resource | DB connection pools, semaphores, and ingress control |
| Flooding per-task executor with unbounded requests | Cheap VTs do not mean unlimited memory/I/O | Backpressure and admission control |
| Relying on request `ThreadLocal` across executor hops | Context does not automatically propagate | Pass context explicitly or use contracted propagation |
| Thinking virtual threads speed up CPU work | CPU remains core-bound | Bound concurrency and benchmark workloads |
| Failing to close executors or cap hanging tasks | Resource leaks, slow shutdown | Lifecycle, timeouts, cancellation, cleanup |
| Treating preview structured concurrency as stable | May not be final in target release | Verify JEP/JDK status and build flags |
| Believing callbacks, CF, and VTs are mutually exclusive | They live at different abstraction layers | Bridge/adapt intentionally where useful |

## 21. Design and testing checklist

When selecting a model for an asynchronous feature:

1. Identify **inputs** as callbacks, futures, or blocking functions.
2. Determine whether the task yields a single final result or a stream of multiple events.
3. Mark steps as **dependent** or **independent**.
4. Specify **executor/thread policies** for expensive work.
5. Define the **success/error contract**: error callback, exceptional completion, or `Future.get` exceptions.
6. Set **request deadlines** and **I/O-source timeouts**.
7. Know whether you are cancelling the **result** or the **actual work**, and who owns that responsibility.
8. Bound downstream concurrency to match real system resources.
9. Enforce **backpressure** when request rates exceed processing capacity.
10. Avoid relying blindly on `ThreadLocal` across continuations switching executors.
11. Ensure cleanup always runs across success, failure, and cancellation paths.
12. Test callbacks firing synchronously, asynchronously, failing, arriving late, or firing repeatedly if allowed by the API.
13. Test CF early failure, `allOf`/`anyOf`, and timeout/cancellation semantics.
14. Test virtual-thread tasks interrupted during `sleep` or waiting I/O.
15. Clarify who **waits for the whole task group to finish** on request end or app shutdown.
16. Measure latency, throughput, memory, connections, and CPU on real systems before optimizing.

**Conclusion:** Choose **callbacks** when source APIs and event listeners fit; choose **`CompletableFuture`** when transforming and composing asynchronous outcomes into a pipeline; choose **virtual threads** when sequential blocking code serves many I/O-waiting tasks well. You can combine them, provided you always design explicit **lifecycles, real cancellation, resource bounds, and task context**.

## 22. Official references

- [`java.util.concurrent.CompletableFuture` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `CompletionStage`, `thenApply`, `thenCompose`, `thenCombine`, `allOf`, `anyOf`, `orTimeout`, `cancel`, and executor policies.
- [`java.util.concurrent.CompletionStage` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionStage.html): completion stage contracts and continuations.
- [`java.util.concurrent.Future` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): `get`, timeouts, `cancel(true)`, and completion status.
- [`java.util.concurrent.ExecutorService` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle management, `submit`, `close`, `shutdownNow`.
- [`java.util.concurrent.Executors` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor` and executor factories.
- [`java.lang.Thread` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): `ofVirtual`, `isVirtual`, interruption, and thread lifecycle.
- [Oracle Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): designing virtual threads for high-volume blocking I/O tasks, CPU bounds, threading, and resources.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): purpose of the modern thread-per-task model.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): update on `synchronized` pinning behavior since JDK 24; avoid applying outdated recommendations.
