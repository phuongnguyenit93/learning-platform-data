# JEP 462 in Java 22 and the Structured Concurrency Roadmap Across Subsequent JDKs

Structured Concurrency groups concurrent tasks into a scope with a clear lifecycle. The parent task creates child tasks, waits for results, and handles errors or cancels them as a group. This organization makes programs easier to follow when a request needs to call multiple independent services at the same time.

JEP 462 introduced Structured Concurrency into Java 22 as its second preview. The idea behind the JEP remains valuable, but the API was significantly redesigned starting in JDK 25. Therefore, this article explains the Java 22 milestone to understand the evolution, while using the JDK 27 API as the latest practical example available before the feature becomes a finalized API in JDK 28.

> **Version milestone in this article:** status information is updated as of 2026-11-24. JDK 27 is the latest GA release at this time and Structured Concurrency is still a preview feature in JDK 27. JEP 543 has been integrated into JDK 28; JDK 28 is not yet GA and its expected release schedule is March 2027.

## 1. The Problem Structured Concurrency Solves

Suppose an API that builds a dashboard page needs to fetch user information, orders, and account balance. These three calls are independent, so they can run concurrently to reduce response time. If each call spawns its own thread or `CompletableFuture`, the parent task has to manually manage several concerns:

- Waiting for all tasks to complete before returning a response.
- Handling the case where one task fails while other tasks are still running.
- Cancelling the remaining tasks when their results are no longer needed.
- Ensuring child tasks do not continue running after the parent request has ended.
- Preserving the relationship between the parent request and the work spawned from it when tracing errors or diagnosing the system.

Without a shared lifecycle management rule, child tasks can become orphaned work: the request has timed out or returned an error, yet some network calls continue running in the background, continuing to consume threads and resources.

Structured Concurrency models related tasks as a tree. The parent task opens a scope, forks child tasks, waits for results, and closes the scope. A child task's lifetime is bounded within the parent's scope; the scope does not close until the child threads finish. As a result, the program's control flow reflects the parent-child relationship of concurrent work.

## 2. Core Principles

### 2.1. A Scope Represents a Group of Related Tasks

`StructuredTaskScope` represents a group of subtasks created to accomplish a parent task. For example, tasks that fetch profile, orders, and access permissions all belong to the same dashboard-loading request. They can run in parallel, but their results are coordinated at a single point in the parent task.

A scope establishes a clear lifecycle boundary. When the scope closes, all threads created to run subtasks within the scope must finish. This prevents subtasks from outliving the unit of work that created them.

### 2.2. The Parent Task Is Responsible for Coordination

The thread that opens the scope is the *owner* of the scope. Under the current API, only the owner may invoke control operations such as `fork`, `join`, and closing the scope. Subtasks focus on performing their own work; the owner decides when to start, wait for, and consume the results.

The typical sequence is:

1. Open the scope with `StructuredTaskScope.open(...)`.
2. Call `fork(...)` for each independent piece of work.
3. Call `join()` to wait for results according to the chosen policy.
4. Read the results after `join()` completes successfully.
5. Close the scope automatically using `try-with-resources`.

### 2.3. Errors and Cancellation Are Coordinated by Policy

When a task fails or a completion condition is met, the scope can cancel the remaining tasks. Cancellation is typically performed by interrupting the threads running the subtasks. Therefore, subtasks must respond to interruption properly; Java does not forcibly terminate threads safely.

The specific policy depends on the `Joiner`. For instance, a group that requires all results can cancel the remaining tasks as soon as an error occurs. A group that only needs one successful result can stop the other tasks as soon as the first result is found.

### 2.4. Structured Concurrency Complements Virtual Threads

Virtual threads make it cheap to create many lightweight threads to serve concurrent tasks, especially I/O-bound work. Structured Concurrency manages the relationships and lifecycle of that group of tasks. The two features complement each other, though they are not synonymous:

- Virtual threads answer the question: which thread runs a task, and how can we create many threads at low cost?
- Structured Concurrency answers the question: which tasks belong to the same unit of work, how do we wait for them, and how do we cancel them?

A default scope in the current API creates virtual threads for forked tasks. A different `ThreadFactory` can be configured when the use case requires it.

## 3. JEP 462 in Java 22

JEP 462, *Structured Concurrency (Second Preview)*, was released with JDK 22. It was the second preview following JEP 453 in JDK 21. Its goal was to make concurrent programming easier to manage by treating a group of subtasks as a single unit of work.

In Java 22, the API resided in the `java.util.concurrent` package and used the `StructuredTaskScope<T>` class. The key operations at that time included:

| Component in JDK 22 | Role |
| --- | --- |
| `StructuredTaskScope<T>` | Represents the scope that manages subtasks. |
| `fork(Callable)` | Creates a subtask that runs concurrently and returns an object representing that task. |
| `join()` / `joinUntil(Instant)` | Waits for subtasks to complete, optionally with a deadline via `joinUntil`. |
| `close()` | Closes the scope and waits for child threads to finish. |
| `ShutdownOnFailure` | Policy that shuts down the scope when a task fails; suitable when results from all tasks are needed. |
| `ShutdownOnSuccess` | Policy that shuts down the scope when a task completes successfully; suitable when only one result is needed. |

The two classes `ShutdownOnFailure` and `ShutdownOnSuccess` expressed two common policies: *invoke all* and *invoke any*. With `ShutdownOnFailure`, when a task fails, the scope requests cancellation of incomplete tasks; the owner can check and propagate the error using `throwIfFailed()`. With `ShutdownOnSuccess`, the first successful result is retained and the remaining tasks are requested to stop.

The Java 22 API is a preview API. To experiment on JDK 22, preview must be enabled at both compile time and runtime:

```bash
javac --release 22 --enable-preview Main.java
java --enable-preview Main
```

This is a historical description of the JEP 462 API shape. The constructors and policy classes listed above were replaced in subsequent evolution. Do not use the Java 22 API pattern as the basis for new code; choose the API matching your target JDK.

## 4. Roadmap from JDK 19 to JDK 28

Structured Concurrency went through multiple rounds of experimentation. Preview rounds allowed the Java development team to gather feedback and refine the API before bringing it into the standard platform.

| JDK | JEP | Stage | Key Takeaway |
| --- | --- | --- | --- |
| 19 | 428 | Incubator | Introduced the Structured Concurrency idea into the JDK for experimentation. |
| 20 | 437 | Second Incubator | Continued refining the design during the incubator phase. |
| 21 | 453 | First Preview | The API became a preview feature. |
| 22 | 462 | Second Preview | The milestone introduced in the Java 22 lesson; the design essentially continued from JDK 21. |
| 23 | 480 | Third Preview | Continued in preview. |
| 24 | 499 | Fourth Preview | Continued in preview before the major API overhaul in JDK 25. |
| 25 | 505 | Fifth Preview | API design changed significantly: switched to the `open(...)` factory and `Joiner` policies. |
| 26 | 525 | Sixth Preview | Further refined `Joiner`, scope configuration, and result/error representation. |
| 27 | 533 | Seventh Preview | API continued to be refined; this is the latest preview API available in a GA JDK release as of 2026-11-24. |
| 28 | 543 | Finalized Standard API | Structured Concurrency was integrated as a non-preview API; JDK 28 was not yet GA as of 2026-11-24. |

The most important change for developers occurred in JDK 25. Instead of creating a scope with constructors and choosing a `ShutdownOnFailure` or `ShutdownOnSuccess` subclass, the new API opens a scope via the static method `StructuredTaskScope.open(...)`. The coordination policy is expressed by a `Joiner`. Subsequent JDKs continued to add and adjust factories, configuration, result types, and exception types.

By JDK 27, `StructuredTaskScope` is an interface with three generic type parameters: the subtask result type (`T`), the `join()` result type (`R`), and the exception type that `join()` can throw (`R_X`). You do not need to declare these three parameters explicitly in ordinary code; the compiler typically infers the types from `open(...)` and `Joiner`.

As of 2026-11-24:

- JDK 27 reached GA on 2026-09-15; Structured Concurrency is still in its seventh preview under JEP 533. Preview must be enabled when compiling and running.
- JEP 543 has been integrated into JDK 28 and removes the preview designation from the API. The API in JDK 28 evolves from the seventh preview design in JDK 27.
- JDK 28 has not yet reached GA. The Java release schedule announces a target date of March 2027, so JDK 28 should not be treated as a generally available release ready for general use at the time this article was updated.

## 5. Current API Shape: `open`, `fork`, `join`, and `Joiner`

The examples below use the JDK 27 API. They still apply to the API integrated into JDK 28; the key difference is that JDK 27 requires enabling preview, whereas JDK 28 with the finalized JEP 543 does not require enabling preview for Structured Concurrency.

Suppose a dashboard page needs to load a user profile and a list of orders. The two operations are independent so they can be forked within the same scope:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record Dashboard(User user, List<Order> orders) {}

Dashboard loadDashboard(String userId)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open()) {
        var userTask = scope.fork(() -> findUser(userId));
        var ordersTask = scope.fork(() -> findOrders(userId));

        // Wait for all tasks to succeed; if one task fails,
        // the scope cancels the remaining tasks and join() throws ExecutionException.
        scope.join();

        // Read results only after join() completes successfully.
        return new Dashboard(userTask.get(), ordersTask.get());
    }
}
```

`User`, `Order`, `findUser`, and `findOrders` are application-defined types and methods. The example focuses on how tasks are coordinated:

1. `open()` opens a scope with the default configuration.
2. Each `fork(...)` launches a subtask on its own thread; by default, a virtual thread.
3. `join()` waits for the tasks under the default policy: all must succeed; if an error occurs, the scope is cancelled and `ExecutionException` is thrown.
4. After `join()` succeeds, `Subtask.get()` returns each task's result.
5. `try-with-resources` closes the scope. The scope guarantees that child threads finish before control flow leaves the `try` block.

With the JDK 27 API, `StructuredTaskScope.open()` uses a default policy equivalent to waiting for all tasks to succeed or shutting down if any task fails. When a different policy is needed, pass a `Joiner` to `open(...)`.

### 5.1. Choosing a Policy via `Joiner`

Built-in `Joiner` implementations cover several common scenarios:

| Joiner | Result of `join()` | Use Case |
| --- | --- | --- |
| `awaitAllSuccessfulOrThrow()` | Waits for all to succeed; returns `null`; throws if any task fails. | Need each task's result via `Subtask` objects, possibly with different data types. |
| `allSuccessfulOrThrow()` | Returns a list of results in fork order if all succeed; throws if any task fails. | Tasks return the same type and results need to be collected into a list. |
| `anySuccessfulOrThrow()` | Returns the result of one successful task; cancels the remaining tasks; throws if all fail. | Calling multiple replicas or equivalent sources where only one result is needed. |
| `allUntil(predicate)` | Returns a list of `Subtask` handles when all complete or when the predicate requests scope cancellation. | Need a custom cancellation policy based on task state. |

The following example only needs a successful result from one of two replicas:

```java
import java.util.concurrent.StructuredTaskScope;

String readFromAnyReplica(String key)
        throws InterruptedException, java.util.concurrent.ExecutionException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {
        scope.fork(() -> readReplica("replica-a", key));
        scope.fork(() -> readReplica("replica-b", key));

        // Returns a successful result; the scope cancels the remaining task.
        return scope.join();
    }
}
```

Do not choose `anySuccessfulOrThrow()` merely to make the program faster. This policy is appropriate when all results are interchangeable. If you need to combine profile, orders, and access permissions into a consistent response, you must wait for all required results.

### 5.2. Configuring a Timeout on a Scope

The new API allows configuring a timeout on the scope. For example, you can open a scope with a `Joiner` and a timeout configuration:

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

var timeout = Duration.ofSeconds(2);

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow(),
        config -> config.withTimeout(timeout))) {
    scope.fork(() -> readReplica("replica-a", key));
    scope.fork(() -> readReplica("replica-b", key));

    String value = scope.join();
}
```

A scope timeout bounds the coordination duration of the tasks. The application still needs appropriate timeouts on underlying network calls, database queries, and libraries. When the timeout triggers, the scope requests cancellation of the tasks; subtasks must respond to interruption to release resources promptly.

## 6. Enabling Preview and Choosing the Right JDK

With JDK 27, Structured Concurrency is still a preview API. You must use JDK 27 and enable preview at both compilation and runtime:

```bash
javac --release 27 --enable-preview -d out src/Main.java
java --enable-preview -cp out Main
```

Preview features can change or be removed between JDK versions. Because the API changed significantly in JDK 25 and continued to be refined in JDK 26–27, you should not take source code from JDK 22 and expect it to compile as-is on a newer JDK. Always check the Javadoc for your exact target JDK and keep preview flags consistent across the compiler, test runner, and runtime.

When using JDK 28 containing JEP 543, Structured Concurrency is a standard API and does not require `--enable-preview` for this feature. However, as of 2026-11-24, JDK 28 is not yet GA; Early Access builds should only be used for evaluation and upgrade preparation. Once JDK 28 reaches GA, re-check the release notes and Javadoc for that specific release before moving to production.

## 7. Implementation Considerations

### 7.1. Subtasks Must Cooperate with Cancellation

Structured Concurrency cannot forcibly terminate a running thread. When a scope cancels tasks, child threads receive an interrupt. Task code should:

- Use interrupt-aware APIs when waiting or performing I/O.
- Never swallow `InterruptedException`. If the exception cannot be propagated, restore the interrupt status with `Thread.currentThread().interrupt()` after appropriate handling.
- Stop early when the thread is observed to be interrupted.
- Set timeouts on I/O operations that may block for a long time.

If a subtask ignores interruption or gets stuck in an uninterruptible operation, `close()` may have to wait a very long time. This is why a scope does not abandon running child threads when the `try` block exits.

### 7.2. Read Results Only After `join()`

A `Subtask` may not have a result yet while the task is still running. Always call `join()` first, and only then read the results of successful tasks. If `join()` throws an exception, handle the error at the parent task layer and let the scope carry out its closing procedure.

### 7.3. Do Not Confuse Structured Concurrency with Virtual Threads

Using virtual threads does not automatically create a parent-child structure for tasks. If each component spawns threads on its own or submits work to a shared executor, the application still has to design waiting, cancellation, and error handling manually. Structured Concurrency adds a management boundary for a group of related work.

Conversely, Structured Concurrency does not make a CPU-bound task run faster than the available CPU cores. The clearest benefit typically appears when multiple independent tasks wait on I/O concurrently. For compute-heavy work, measure and control the degree of parallelism appropriately.

### 7.4. Choose the Right Scope of Work

Structured Concurrency fits when subtasks serve a parent unit of work and must finish before the parent completes. For background work that lives independently after a request ends, scheduled jobs, or messages requiring durable processing, use a queue, scheduler, or background service suited to that lifecycle requirement.

### 7.5. A Scope Does Not Eliminate Data Races

Subtasks can still access the same mutable data. Lifecycle structuring manages execution time, errors, and cancellation; it does not automatically make shared data thread-safe. Prefer immutable data, pass separate inputs to each task, or use proper synchronization when sharing mutable state is genuinely necessary.

## 8. When Should You Use It?

Consider Structured Concurrency when an operation needs to split into a group of independent tasks, for example:

- A request needs to call multiple internal services concurrently and combine the results.
- An operation fetches data from multiple replicas and only needs the first successful result.
- A workflow needs to run multiple independent steps, but must cancel the rest if a required step fails.
- A parent task needs to bound execution time and centrally manage its child tasks.

You do not need to create a scope for every asynchronous call. If a task has no lifecycle relationship with the parent task, needs to outlive the request, or is simply one step in an asynchronous pipeline already well managed by another tool, choose a more suitable mechanism.

## 9. Key Takeaways

- JEP 462 was the second preview of Structured Concurrency in JDK 22. Its core idea is organizing related tasks into a group whose lifetime is bounded within the parent task.
- The Java 22 API used `StructuredTaskScope` with the policy classes `ShutdownOnFailure` and `ShutdownOnSuccess`; this is a historical API shape, not the current API.
- Starting in JDK 25, the API moved to `StructuredTaskScope.open(...)` and `Joiner`. JDK 27 remains a preview, while JEP 543 graduates the API out of preview in JDK 28.
- `fork()` launches a subtask, `join()` coordinates the results, and `close()` ensures subtasks finish before the scope closes.
- Task cancellation relies on interruption. Subtask code must respond to interrupts and should bound I/O operations with timeouts.
- Virtual threads and Structured Concurrency complement each other: one makes creating many lightweight threads cheap, while the other manages the relationships and lifecycle of the task group.

## References

- [JEP 462: Structured Concurrency (Second Preview)](https://openjdk.org/jeps/462)
- [JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505)
- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525)
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543)
- [Java SE 27 API: `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Java SE 27 API: `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Oracle: Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Java Release Timeline](https://ops.java/releases/)
