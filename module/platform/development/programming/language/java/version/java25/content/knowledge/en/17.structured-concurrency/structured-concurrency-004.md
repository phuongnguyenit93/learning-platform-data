# Coordinating join, Task Cancellation, Thread Interruption, and Execution Deadlines

## 1. Context and API Status

This article belongs to the **Structured Concurrency** chapter of module **JAVA_VERSION_JAVA25**. Structured Concurrency helps group related subtasks into a single unit of work. Instead of creating threads or submitting tasks and manually managing multiple `Future` instances, code opens a scope, forks tasks, joins according to a policy, and closes the scope within the same `try`-with-resources structure.

In an aggregation request, an application may need to call a profile service, inventory service, and recommendation service concurrently. These tasks belong to the same business operation: the results are only meaningful when the parent request decides how to coordinate them, handle failures, and terminate them. Structured Concurrency makes that parent–child relationship and lifecycle explicit.

**Version status to remember:**

- **JDK 25 — JEP 505, Structured Concurrency (Fifth Preview):** the `StructuredTaskScope` API remains preview. Preview must be enabled when compiling and running.
- **JDK 26 — JEP 525, Sixth Preview:** the API continues to be adjusted.
- **JDK 27 — JEP 533, Seventh Preview:** the feature remains preview; the API continues to change compared to JDK 25.

Therefore, the code examples in this article are written accurately for **JDK 25**. When using JDK 26/27, read the Javadoc and JEP of the target version, then update the code for that release's preview API. Do not treat this API as stable simply because it has appeared across multiple preview rounds.

In JDK 25, the current usage is `StructuredTaskScope.open(...)`, `fork(...)`, `join()`, `Joiner`, and `close()`. Do not copy examples from older preview rounds where the API shape or scope policies changed.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the owner → scope → subtasks → join → close lifecycle.
2. Choose a join policy suited to business requirements.
3. Understand when a failure cancels sibling tasks.
4. Distinguish scope cancellation from thread interruption and actual task termination.
5. Write subtasks that respond properly to interrupts.
6. Set a timeout/deadline for the entire group of tasks.
7. Handle `InterruptedException`, `FailedException`, and `TimeoutException`.
8. Understand why `close()` can wait a long time if a task does not cooperate.
9. Combine `StructuredTaskScope` with virtual threads and `ScopedValue`.
10. Know when to use structured concurrency and when an independent background job is more appropriate.

## 2. From Isolated Tasks to a Task Tree

### 2.1. Problems with Manually Managing Multiple Futures

A familiar implementation is submitting multiple tasks to an executor and waiting for results manually:

~~~java
Future<Profile> profile = executor.submit(() -> loadProfile(userId));
Future<List<Order>> orders = executor.submit(() -> loadOrders(userId));

try {
    return new Dashboard(profile.get(), orders.get());
} catch (ExecutionException e) {
    profile.cancel(true);
    orders.cancel(true);
    throw new DashboardException(e.getCause());
}
~~~

The snippet above can work, but the caller must coordinate many details manually:

- If one task fails, the remaining tasks must be cancelled on every handling branch.
- Submitted tasks must be awaited or cleaned up.
- Timeout and interruption must be handled per Future.
- Care must be taken not to forget cancel when a branch throws an exception.
- Tasks must be prevented from continuing to run orphaned after the request finishes.

Structured Concurrency moves these responsibilities into a scope with an explicit lifecycle. Subtasks can still run concurrently, but they belong to a parent operation and must be handled before the scope closes.

### 2.2. Structure of a Scope

~~~mermaid
flowchart TD
    R["Request / parent task"] --> O["Open StructuredTaskScope"]
    O --> F1["fork: load profile"]
    O --> F2["fork: load orders"]
    O --> F3["fork: load recommendations"]
    F1 --> J["join per Joiner policy"]
    F2 --> J
    F3 --> J
    J -->|Succeeds per policy| V["Read / aggregate results"]
    J -->|Error, timeout, or short-circuit| C["Cancel scope and interrupt running tasks"]
    V --> X["close"]
    C --> X
    X --> D["Child tasks have finished"]
~~~

A scope has the following components:

- **Owner thread:** the thread that opens the scope. Only the owner may call `fork`, `join`, and `close`.
- **Subtask:** a task created via `scope.fork(...)`.
- **Joiner:** the policy deciding what `join()` waits for and what result it returns.
- **Configuration:** configures `ThreadFactory`, scope name, and timeout.
- **close():** closes the scope, cancels unfinished tasks, and waits for all child threads to finish.

By default, `StructuredTaskScope.open()` creates a virtual thread for each subtask. The scope does not create a fixed thread pool; it uses the configuration's thread factory, which defaults to a virtual-thread factory.

### 2.3. JDK 25 Structural Rules

| Rule | Meaning |
| --- | --- |
| Scope has one owner | The thread opening the scope must be the one calling `fork`, `join`, `close` |
| `fork` before `join` | No more forking after join has been called |
| `join` called only once | A scope has a single result coordination point |
| Read results after join | `Subtask.get()` is only used after join and when the task succeeded |
| Scope must be closed | Typically via `try`-with-resources |
| `close` waits for child tasks to finish | Child tasks cannot run past the scope's lifecycle |

These are intentional constraints. They prevent a subtask from outliving the parent operation or results from being read before a task finishes.

## 3. join: Waiting by Policy Instead of Arbitrarily

### 3.1. Default Policy

JDK 25 example:

~~~java
import java.util.concurrent.StructuredTaskScope;

record Dashboard(Profile profile, List<Order> orders) {}

Dashboard loadDashboard(String userId) throws InterruptedException {
    try (var scope = StructuredTaskScope.open()) {
        var profile = scope.fork(() -> loadProfile(userId));
        var orders = scope.fork(() -> loadOrders(userId));

        scope.join();

        return new Dashboard(profile.get(), orders.get());
    }
}
~~~

`open()` with no arguments uses the default policy `awaitAllSuccessfulOrThrow()`:

- Waits for child tasks to complete successfully.
- If a child task fails, the scope is cancelled.
- Incomplete child tasks are interrupted.
- `join()` throws `StructuredTaskScope.FailedException`, with the first failed task's exception as the cause.
- If all succeed, `join()` returns `null`; individual results are read from `Subtask.get()`.

`Subtask.get()` is not a way to wait on a task. Call `join()` first, and then read the results.

### 3.2. Built-in Joiners in JDK 25

JDK 25 provides the following common policies:

| Joiner | `join()` returns | When a task fails |
| --- | --- | --- |
| `awaitAllSuccessfulOrThrow()` | `null` after all succeed | Cancels scope and throws error |
| `allSuccessfulOrThrow()` | Stream of `Subtask` when all succeed | Cancels scope and throws error |
| `anySuccessfulResultOrThrow()` | Result of the first successful task | If all fail, throws error |
| `awaitAll()` | `null` when all tasks finish | Does not auto-cancel scope or throw child errors |

Choose a Joiner based on the semantics of the results:

- Use `awaitAllSuccessfulOrThrow()` when tasks may return different types and all are required to succeed.
- Use `allSuccessfulOrThrow()` when tasks return the same type and a stream of successful subtasks is needed.
- Use `anySuccessfulResultOrThrow()` when only the first successful result is needed, such as querying multiple replicas.
- Use `awaitAll()` when you want to wait for all tasks to finish and then inspect each task's state manually, even if some tasks failed.

### 3.3. allSuccessfulOrThrow() for Collecting Same-Type Results

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

List<String> loadNames(List<String> userIds) throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow())) {

        userIds.forEach(id -> scope.fork(() -> loadName(id)));

        return scope.join()
            .map(StructuredTaskScope.Subtask::get)
            .toList();
    }
}
~~~

`join()` returns a stream of `Subtask<String>` in fork order when all succeed. If a task fails, Joiner cancels the scope and `join()` throws `FailedException`.

Do not retain or reuse a Joiner object across multiple scopes. The Javadoc requires creating a new Joiner for each scope; Joiner callbacks can be invoked concurrently from multiple threads.

### 3.4. anySuccessfulResultOrThrow() for First-Result Strategy

Suppose an application has two replicas serving the same data:

~~~java
import java.util.concurrent.StructuredTaskScope;

Product findFromFastestReplica(String productId)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<Product>anySuccessfulResultOrThrow())) {

        scope.fork(() -> eastReplica.find(productId));
        scope.fork(() -> westReplica.find(productId));

        return scope.join();
    }
}
~~~

When one replica returns a successful result, Joiner finishes early, cancels the scope, and interrupts the remaining replica. If all replicas fail, `join()` throws `FailedException`.

This approach is useful for:

- Reading from equivalent replicas.
- Calling multiple fallback sources with the same contract.
- Selecting the first valid result when results from remaining sources are unnecessary.

Do not use it if each task produces a required piece of data that must be aggregated. Cancelling the remaining tasks is the intended behavior of the "first successful result" policy.

### 3.5. awaitAll() When Each State Must Be Handled Individually

`awaitAll()` waits for all tasks to finish without automatically cancelling the scope when a task fails. After join, the owner can inspect `Subtask.state()` and `Subtask.exception()`:

~~~java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>awaitAll())) {

    var first = scope.fork(() -> fetchPrimary());
    var second = scope.fork(() -> fetchSecondary());

    scope.join();

    if (first.state() == StructuredTaskScope.Subtask.State.SUCCESS) {
        use(first.get());
    } else if (first.state() == StructuredTaskScope.Subtask.State.FAILED) {
        logFailure(first.exception());
    }

    if (second.state() == StructuredTaskScope.Subtask.State.SUCCESS) {
        use(second.get());
    } else if (second.state() == StructuredTaskScope.Subtask.State.FAILED) {
        logFailure(second.exception());
    }
}
~~~

States to understand:

- `SUCCESS`: task finished normally; `get()` can be called after join.
- `FAILED`: task ended with an exception; `exception()` can be read after join.
- `UNAVAILABLE`: task does not yet have an available result, e.g., the scope was cancelled before the task completed.

Use `awaitAll()` when individual task errors are data to be classified, or when tasks primarily produce controlled side effects. If business logic requires all results to succeed, use a Joiner with an explicit fail-fast policy.

## 4. Cancelling Tasks: Scope Cancellation and Triggers

### 4.1. What Does Cancelling a Scope Mean?

When a scope is cancelled:

1. The scope prevents starting additional subtasks.
2. The JVM sends interrupts to threads running incomplete tasks.
3. `join()` is woken up to return a result or throw an exception per the Joiner.
4. `close()` still waits for all child threads to finish.

Cancelling a scope is not a command that forces threads to stop immediately. Java does not forcibly terminate a thread running application code. Subtasks must recognize the interrupt and exit on their own.

### 4.2. Common Cancellation Scenarios

| Cause | What Happens |
| --- | --- |
| A subtask fails with default `awaitAllSuccessfulOrThrow()` | Scope cancels remaining subtasks and `join()` throws `FailedException` |
| A subtask succeeds with `anySuccessfulResultOrThrow()` | Scope cancels incomplete subtasks and `join()` returns the first successful result |
| Scope timeout expires | Scope is cancelled, running tasks receive interrupts, and `join()` throws `TimeoutException` |
| Owner leaves `try` block before joining | `close()` cancels scope, interrupts unfinished tasks, and waits for them to finish |
| Owner calls `close()` | Scope cancels unfinished tasks and then waits for all child threads to finish |

There is no standalone `shutdown()` call in the JDK 25 API to replace the lifecycle above. Joiner policies, timeout, and `close()` control cancellation.

### 4.3. Checking Whether the Scope Has Been Cancelled

`scope.isCancelled()` indicates whether the scope has been cancelled or is in the process of cancelling:

~~~java
while (hasMoreWork()) {
    if (scope.isCancelled()) {
        break;
    }

    submitNextSubtask();
}
~~~

This check is useful when the owner has a long forking phase. If a task has already caused the scope to cancel or a timeout occurred, the owner can stop creating more work.

`isCancelled()` does not prove that all child tasks have terminated. Interrupt delivery and task termination may still be underway. `close()` is the point that waits until child threads have finished.

## 5. Interrupt: Subtasks Must Cooperate with Cancellation

### 5.1. An Interrupt Is a Signal, Not a Kill Button

An interrupt is a mechanism asking a thread to stop or alter its current activity. How it responds depends on the code and the APIs being called:

- `Thread.sleep`, `BlockingQueue.take`, and many blocking operations can throw `InterruptedException`.
- CPU-bound loops need to proactively check for interrupts.
- I/O APIs or external libraries may not respond to interrupts immediately.
- A task calling a remote service needs a timeout on the HTTP/RPC client, because thread interruption does not guarantee the remote server stops processing.

If a task ignores interrupts or blocks indefinitely in an uninterruptible API, the scope may fail to close within the desired time.

### 5.2. Writing CPU-Bound Loops That Check for Interrupts

~~~java
long calculateReport(List<Record> records) throws InterruptedException {
    long total = 0;

    for (Record record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Report calculation cancelled");
        }

        total += calculateContribution(record);
    }

    return total;
}
~~~

Use `isInterrupted()` to check without clearing the interrupt status. `Thread.interrupted()` is a static method that checks the current thread and clears the status; do not call it carelessly unless the code has a plan to handle the signal.

A large loop can check in batches to reduce check overhead, but choose a batch interval that keeps the task responsive enough.

### 5.3. Do Not Swallow InterruptedException

Incorrect example:

~~~java
try {
    Thread.sleep(10_000);
} catch (InterruptedException ignored) {
    // Keep processing as if nothing happened.
}
~~~

When `InterruptedException` is thrown, the interrupt status has usually already been cleared. If the exception is ignored, the task will no longer respond properly to the cancellation request.

If the exception can propagate out of `Callable`, let the task terminate:

~~~java
Callable<Result> task = () -> {
    return blockingOperation(); // May throw InterruptedException
};
~~~

If you must adapt to an API that does not declare checked exceptions, restore the interrupt status and exit with an appropriate exception:

~~~java
try {
    return blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Task interrupted");
}
~~~

Do not catch `InterruptedException` and continue normal work. If cleanup is needed, use `finally` to close resources and then let interruption propagate out.

### 5.4. Use Timeouts for External I/O

A scope timeout alone cannot guarantee that every socket, JDBC driver, or external SDK stops immediately when the thread is interrupted.

For example, with an HTTP client, also configure the request timeout:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofMillis(700))
    .GET()
    .build();

HttpResponse<String> response =
    httpClient.send(request, HttpResponse.BodyHandlers.ofString());
~~~

The timeout on the HTTP request bounds the network operation's wait time per client configuration. The scope timeout manages the task group lifecycle. These two layers complement each other.

With JDBC, check the driver's query timeout/cancel behavior. With RPC, set a deadline on the client and propagate the remaining budget to the service. Do not rely solely on interrupts if the library does not guarantee responsiveness to them.

## 6. Deadlines and Timeouts for the Entire Task Group

### 6.1. Configuring Timeout in JDK 25

JDK 25 allows opening a scope with a Joiner and a configuration function. `withTimeout(Duration)` sets a deadline for the scope:

~~~java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

Dashboard loadDashboard(String userId) throws InterruptedException {
    var joiner =
        StructuredTaskScope.Joiner.<Object>awaitAllSuccessfulOrThrow();

    try (var scope = StructuredTaskScope.open(
            joiner,
            config -> config.withTimeout(Duration.ofMillis(800)))) {

        var profile = scope.fork(() -> loadProfile(userId));
        var balance = scope.fork(() -> loadBalance(userId));

        scope.join();

        return new Dashboard(profile.get(), balance.get());
    }
}
~~~

In this example, `Object` is the common result type for the Joiner so the two tasks can return different types. Each variable `profile` and `balance` still retains its `Subtask<Profile>` or `Subtask<Balance>` type respectively.

When the timeout expires before the scope finishes joining:

- The scope is cancelled.
- Incomplete child tasks receive an interrupt.
- `join()` throws `StructuredTaskScope.TimeoutException`.
- Upon exiting the block, `close()` waits for child tasks to actually finish.

### 6.2. Timeout Starts When Opening the Scope

`StructuredTaskScope`'s timeout starts counting from the moment `open(...)` is called, not just from when `join()` begins.

Therefore, the time budget includes:

- Time to create the scope.
- The phase of forking subtasks.
- Time waiting inside join.

If the code does substantial work before calling `join()`, that work still consumes the deadline. This is why you should not open a scope too early and then perform a long preparation phase before forking.

### 6.3. Handling Timeout and Failure

~~~java
Dashboard loadDashboard(String userId) throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<Object>awaitAllSuccessfulOrThrow(),
            config -> config.withTimeout(Duration.ofMillis(800)))) {

        var profile = scope.fork(() -> loadProfile(userId));
        var balance = scope.fork(() -> loadBalance(userId));

        scope.join();
        return new Dashboard(profile.get(), balance.get());

    } catch (StructuredTaskScope.TimeoutException e) {
        throw new DashboardTimeoutException("Dashboard deadline exceeded", e);
    } catch (StructuredTaskScope.FailedException e) {
        throw new DashboardException("A dashboard subtask failed", e.getCause());
    }
}
~~~

`FailedException` represents Joiner's failure outcome. `TimeoutException` indicates the scope deadline has expired. `InterruptedException` indicates the owner thread was interrupted while waiting on join; the example lets the exception propagate to the caller so the caller can decide to cancel the request.

Note the execution order: when an exception leaves the `try` block, Java invokes `close()` before entering `catch`. If a subtask does not respond to interrupts, `close()` may continue waiting, so `catch TimeoutException` does not mean the caller always receives the exception right at the moment of timeout.

### 6.4. Using a Shared Deadline Across Nested Calls

A request may call multiple service layers. If each layer sets a fresh timeout without subtracting time already spent, total execution time can exceed the request's deadline.

You can create an absolute deadline at the parent layer and pass the remaining budget down to child operations:

~~~java
Instant deadline = Instant.now().plus(Duration.ofSeconds(2));

Duration remaining = Duration.between(Instant.now(), deadline);
if (remaining.isNegative() || remaining.isZero()) {
    throw new TimeoutException("Request deadline exceeded");
}
~~~

The snippet above illustrates how to compute the remaining budget; in production, use an appropriate clock and check the deadline before opening the scope. Then configure the scope timeout with the remaining time and pass the same budget to HTTP/RPC/database clients.

Do not add the full original timeout again at each layer. If a request has a 2-second budget, every sub-operation must use the remaining portion of that budget.

## 7. close(): Guaranteeing Child Tasks Do Not Outlive the Scope

### 7.1. close Always Cancels Incomplete Tasks and Waits

`StructuredTaskScope.close()` performs two actions in order:

1. Cancels the scope if not already cancelled, sending interrupts to incomplete child tasks.
2. Waits for all child threads to finish.

Therefore `close()` can wait a long time if a task:

- Ignores interrupts in a loop.
- Blocks in an uninterruptible API.
- Waits on a remote call with no timeout.
- Holds a lock with no exit path.
- Runs non-terminating cleanup.

This is intentional behavior: the scope does not permit child tasks to continue running orphaned after the parent block has closed.

### 7.2. Why Timeout Is Not a Hard Deadline for the Entire Process

Suppose the scope timeout is 500 ms, but a task is waiting inside a native library that ignores interrupts. After the scope times out:

- `join()` receives `TimeoutException`.
- The scope sends an interrupt.
- `close()` waits for the task to finish.
- If the task remains stuck, the owner stays blocked inside `close()`.

Thus, a scope timeout is a mechanism to trigger cancellation at a deadline, not a mechanism to forcibly kill threads. To achieve practical bounds on completion time, ensure child operations have appropriate timeouts/cancellation.

### 7.3. Owner Interrupted During join

`join()` declares `throws InterruptedException`. If the owner is interrupted while waiting:

- `join()` throws `InterruptedException`.
- `try`-with-resources still invokes `close()`.
- `close()` cancels remaining tasks and waits for them to finish.
- If the owner is interrupted while `close()` is waiting, `close()` continues waiting for tasks to finish and restores the interrupt status before completing.

Example of a boundary that can propagate interruption outward:

~~~java
Dashboard handle(String userId) throws InterruptedException {
    try (var scope = StructuredTaskScope.open()) {
        var profile = scope.fork(() -> loadProfile(userId));
        var orders = scope.fork(() -> loadOrders(userId));

        scope.join();
        return new Dashboard(profile.get(), orders.get());
    }
}
~~~

If the calling layer catches `InterruptedException` and does not propagate it further, that layer must restore the interrupt status:

~~~java
try {
    return handle(userId);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new RequestCancelledException(e);
}
~~~

Do not turn interruption into a fake successful result. It is an execution flow control signal.

## 8. Combining StructuredTaskScope with ScopedValue

JDK 25 allows subtasks to inherit `ScopedValue` bindings captured when opening the scope.

~~~java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

Dashboard handle(String requestId, String userId)
        throws InterruptedException {

    return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(() -> {
                audit("load-profile", REQUEST_ID.get());
                return loadProfile(userId);
            });

            var orders = scope.fork(() -> {
                audit("load-orders", REQUEST_ID.get());
                return loadOrders(userId);
            });

            scope.join();
            return new Dashboard(profile.get(), orders.get());
        }
    });
}
~~~

When `StructuredTaskScope` is opened, the JVM captures the current `ScopedValue` bindings. Tasks forked in the scope inherit those bindings.

Important rules:

- Bindings are captured when opening the scope.
- Bindings at fork time must match the bindings captured when opening the scope.
- A child task can rebind within its own scope; when the rebind scope exits, the previous binding is restored.
- Values shared across threads must be immutable or all mutable accesses must be synchronized.
- When the scope closes, the owner waits for child tasks to finish, so the owner's binding is not restored prematurely while child tasks are still using it.

This mechanism fits request IDs, tenant metadata, or immutable correlation context. Do not put unsafe mutable objects into `ScopedValue` and have multiple child tasks modify them concurrently.

## 9. Configuring Threads and Observing Scopes

### 9.1. Naming Virtual Threads

By default, the scope creates unnamed virtual threads. You can supply a `ThreadFactory` if observable names are needed:

~~~java
ThreadFactory factory = Thread.ofVirtual()
    .name("order-task-", 0)
    .factory();

var joiner =
    StructuredTaskScope.Joiner.<Object>awaitAllSuccessfulOrThrow();

try (var scope = StructuredTaskScope.open(
        joiner,
        config -> config.withThreadFactory(factory)
                        .withName("order-request"))) {

    var inventory = scope.fork(() -> reserveInventory(orderId));
    var payment = scope.fork(() -> authorizePayment(orderId));

    scope.join();
    return new CheckoutResult(inventory.get(), payment.get());
}
~~~

Scope names and thread names help operators identify task groups in thread dumps or observability tools. Include only necessary identifying details; avoid names containing tokens or personal data.

### 9.2. Using Thread Dumps for Investigation

While the application is running, the JVM can be inspected with:

~~~bash
jcmd -l
jcmd <pid> Thread.print
~~~

Thread dumps help inspect virtual threads, stack traces, and task relationships at runtime. Combine scope/thread names with request IDs in logs or JFR to investigate:

- Which task is waiting on I/O?
- Which task has not finished after cancellation?
- Is the owner in `join()` or `close()`?
- Is a child task stuck in an uninterruptible blocking API?

A thread dump is a point-in-time snapshot. If a task appears hung, take multiple dumps spaced a short interval apart and compare stacks.

## 10. Structured Concurrency and Other Concurrency Choices

| Need | Suitable Tool | Reason |
| --- | --- | --- |
| Group of subtasks belonging to a request that must finish before returning response | `StructuredTaskScope` | Lifecycle, errors, and cancellation are coordinated per scope |
| Running a background task that outlives the request | Executor or message broker | Task has a lifecycle independent of the request |
| Asynchronous pipeline with many stages and composition | `CompletableFuture` or reactive framework | Expresses stage/dependency chains and composition |
| Many blocking tasks with parent–child relationship | Structured Concurrency + virtual threads | One virtual thread per subtask, managed by scope |
| Parallel data processing over batches/collections | Parallel streams or ForkJoinPool depending on workload | Model fits data transformations |
| Long-lived tasks like schedulers, consumers, or daemons | Separate executor/service lifecycle | Should not be bound to a short-lived request scope |

Structured Concurrency does not replace every concurrency API. It fits when a group of tasks shares a lifecycle and results must be coordinated before the parent task proceeds.

In particular, do not use a request scope to run background work that must survive after the response is returned. For background jobs, send a message or create a task whose lifecycle is managed by a dedicated component/service.

## 11. Compiling and Running Examples on JDK 25

Structured Concurrency in JDK 25 is a preview API. Preview must be enabled at both compile time and runtime.

Example with source `DashboardDemo.java`:

~~~bash
javac --release 25 --enable-preview -d out DashboardDemo.java
java --enable-preview -cp out DashboardDemo
~~~

If using Maven or Gradle, configure `--enable-preview` for both the compiler and the JVM running tests/applications. Enable preview only for the module or source set actually using this API if the project can isolate its scope.

Check the runtime:

~~~bash
java -version
javac -version
~~~

Use the exact JDK 25 to compile and run JEP 505 code. Preview APIs are tied to a specific release; class files or source using one release's preview cannot be assumed to be automatically compatible with subsequent releases.

### 11.1. Old Examples to Avoid

Previous preview rounds changed the API multiple times. Do not take code from an old article and assume it compiles on JDK 25.

| Common Old Guidance | How It Is Done in JDK 25 |
| --- | --- |
| Using old policy classes like `ShutdownOnFailure` or `ShutdownOnSuccess` | Use `StructuredTaskScope.Joiner` and corresponding factory methods |
| Calling shutdown APIs from earlier preview versions | Choose Joiner, configure timeout, let `close()` manage lifecycle |
| Using old scope constructors/APIs | Open scopes with `StructuredTaskScope.open(...)` |
| Using preview examples without noting the release | Check the JEP and Javadoc of the exact JDK before copying |

The goal is to learn the version-accurate JDK 25 API. Preview APIs can change; do not use code from JDK 21–24 without cross-checking.

## 12. Design Errors and Remedies

| Mistake | Consequence | Redesign |
| --- | --- | --- |
| Forgetting to call `join()` after forking | `close()` reports structural error after closing scope | Join per policy before leaving the block |
| Calling `fork()` after `join()` | Violates lifecycle | Complete the forking phase before the join point |
| Calling scope from a non-owner thread | `WrongThreadException` | Only the owner controls the scope |
| Calling `Subtask.get()` before join | Result not yet ready | Join first, then read |
| Catching and ignoring `InterruptedException` | Task keeps running after cancellation | Propagate exception or restore interrupt |
| Task does not respond to interrupts | `close()` waits a very long time | Check interrupts and set I/O timeouts |
| Using `awaitAll()` without reading states | Task errors get ignored | Check `state()` and `exception()` |
| Using `anySuccessfulResultOrThrow()` when all results are needed | Remaining tasks get cancelled after the first result | Use a Joiner that waits for all to succeed |
| Setting overly large timeouts at every layer | Total deadline exceeds request budget | Propagate remaining deadline down the layers |
| Using scope for background jobs | Request has to wait for work unrelated to response | Move to message queue or separate lifecycle |
| Sharing mutable context across child tasks | Race condition | Use immutable values or synchronization |

## 13. Procedure for Investigating Slow Cancellation

When a request times out yet threads remain alive, inspect step by step:

1. **Locate the owner:** is the owner in `join()`, `close()`, or code outside the scope?
2. **Check scope status:** does `isCancelled()` return `true`?
3. **Capture thread dump:** are child tasks in a socket read, database call, lock wait, or CPU loop?
4. **Check interrupt handling:** do tasks check interrupts or propagate `InterruptedException`?
5. **Check downstream timeouts:** do HTTP/RPC/database clients have their own timeouts?
6. **Check cleanup:** does `finally` block while closing resources?
7. **Reproduce under control:** reduce workload, use a short timeout, and record the time from cancellation until `close()` completes.

Do not conclude that the scope is buggy simply because `close()` takes time. Identify which task fails to terminate and which API is holding that task.

## 14. Implementation Checklist

### Design

- [ ] Subtasks belong to the same business operation.
- [ ] The owner is the thread controlling the entire scope.
- [ ] Joiner accurately reflects result requirements.
- [ ] Clearly defined which failures must cancel sibling tasks.
- [ ] Identified request deadline and remaining budget.

### Implementation

- [ ] Scope opened with `try`-with-resources.
- [ ] All forks completed before calling join.
- [ ] Join called exactly once.
- [ ] `Subtask.get()` read only after join and task success.
- [ ] `FailedException`, `TimeoutException`, `InterruptedException` handled.
- [ ] Subtasks respond to interrupts.
- [ ] I/O clients have individual timeouts.
- [ ] Scope is not used for background tasks outliving the request.

### Operations

- [ ] Preview enabled properly for JDK 25 at compile time and runtime.
- [ ] Recorded JDK version/build and JVM options.
- [ ] Scope/thread names configured if observability is needed.
- [ ] Thread dumps captured when investigating slow cancellation.
- [ ] Measured `join()` and `close()` duration under representative workloads.
- [ ] Re-verify API when upgrading to JDK 26/27.

## 15. Capstone Practice Exercise

**Scenario:** a checkout endpoint needs to check inventory, calculate shipping fees, and authorize payment concurrently. The response may only be returned when all three results succeed. If one task fails or exceeds the 1.5-second deadline, the remaining tasks must be cancelled.

### Part A — Creating the Scope and Joining

1. Create a `StructuredTaskScope` via `open()`.
2. Fork three tasks with different result types.
3. Call `join()` exactly once.
4. Read the three results after joining.
5. Aggregate `CheckoutResult`.

**Pass** when all three tasks run concurrently and the owner only reads results after join.

### Part B — Error Handling

1. Have one task throw `IOException`.
2. Observe `FailedException` from join.
3. Record the failure's cause.
4. Verify sibling tasks receive an interrupt.
5. Check that `close()` waits for the remaining tasks to finish.

**Pass** when you distinguish the original error from tasks cancelled as a result of that error.

### Part C — Adding a Deadline

1. Open the scope with `awaitAllSuccessfulOrThrow()`.
2. Configure `withTimeout(Duration.ofMillis(1500))`.
3. Make one task slower than the deadline.
4. Catch `TimeoutException`.
5. Measure the actual time until `close()` finishes.
6. Set individual timeouts for HTTP/RPC/database calls.

**Pass** when you can explain why a scope timeout can occur before the caller exits `close()`.

### Part D — Testing Interrupts

1. Write a CPU-bound task that checks `isInterrupted()`.
2. Write a blocking task using an interruptible API.
3. Trigger cancellation via failure or timeout.
4. Verify both tasks terminate and cleanup runs.
5. Write an example task that ignores interrupts to observe `close()` waiting.

**Pass** when no forcible thread termination is used and you understand cancellation is cooperative.

### Part E — Observability and Context

1. Name the scope `checkout`.
2. Name virtual threads using `ThreadFactory`.
3. Bind a request ID using `ScopedValue` before opening the scope.
4. Read the request ID in child tasks.
5. Take a thread dump and identify the running tasks.

**Pass** when child tasks receive the right context and can be identified in the thread dump.

## 16. Self-Assessment Questions

1. According to what principle does Structured Concurrency group tasks?
2. Why should `StructuredTaskScope` be used inside `try`-with-resources?
3. Which thread is the owner of a scope?
4. Why may `fork()` not be called after `join()`?
5. Which default Joiner does `StructuredTaskScope.open()` use in JDK 25?
6. When one task fails, what happens to sibling tasks under the default policy?
7. How does `allSuccessfulOrThrow()` differ from `awaitAllSuccessfulOrThrow()` in result type?
8. When should `anySuccessfulResultOrThrow()` be used?
9. Does `awaitAll()` automatically cancel the scope when a task fails?
10. Why may `Subtask.get()` only be called after join?
11. Does scope cancellation forcibly stop child threads?
12. What must a child task do to respond to interrupts?
13. Why should `InterruptedException` not be swallowed?
14. What is the difference between `Thread.isInterrupted()` and `Thread.interrupted()`?
15. From what point in time does a scope's timeout begin counting?
16. Does `TimeoutException` guarantee the caller exits `close()` immediately?
17. Why do HTTP/RPC/database clients need their own timeouts?
18. What does `close()` do with incomplete tasks?
19. How does `StructuredTaskScope` inherit `ScopedValue` bindings?
20. Which preview round is JEP 505 in JDK 25?
21. Why does code using Structured Concurrency on JDK 25 require enabling preview at both compile time and runtime?
22. How do JDK 26 and JDK 27 continue changing the status of this API?
23. When should a background job be managed by an executor or message broker instead of a request scope?
24. What information should be collected when investigating a slow `close()`?

## 17. Official References

- [OpenJDK JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): design and API changes for JDK 25.
- [Java SE 25 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `fork`, `join`, `close`, timeout, cancellation, and ScopedValue inheritance.
- [Java SE 25 API — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): policies `allSuccessfulOrThrow`, `anySuccessfulResultOrThrow`, `awaitAllSuccessfulOrThrow`, and `awaitAll`.
- [Java SE 25 API — StructuredTaskScope.Configuration](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html): configuring thread factory, scope name, and timeout.
- [Oracle Java 25 Core Libraries — Structured Concurrency](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): workflow for using scopes, joiners, exception handling, and thread observation.
- [Oracle JDK 25 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): enabling preview when compiling and running.
- [JDK 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): JEP 525, Structured Concurrency Sixth Preview.
- [JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): JEP 533, Structured Concurrency Seventh Preview.
