# Organizing Subtasks in a Scope with a Clear Lifecycle

A request in an application often needs to call multiple independent services: fetching a user profile, reading orders, loading access permissions, or querying a catalog. Running sequentially increases total wait time; running concurrently can reduce latency, but it also introduces a subtle problem: when the parent request ends or one task fails, the remaining subtasks may keep running, holding resources and performing unintended side effects.

**Structured Concurrency** organizes subtasks into a group with a parent–child relationship and a well-defined lifecycle scope. That scope determines where tasks are created, how results are awaited, the error-handling policy, and when child threads must terminate. Java 25 provides the experimental API **StructuredTaskScope** in package **java.util.concurrent** via **JEP 505 — Structured Concurrency (Fifth Preview)**.

This article belongs to the **Structured Concurrency** chapter of module **JAVA_VERSION_JAVA25**. The content uses the exact Java 25 preview API: **StructuredTaskScope.open()**, **fork()**, **join()**, **close()**, **Subtask**, and **Joiner**. It also places the Java 25 API in current context: JDK 27 still shipped Structured Concurrency in its seventh preview; JEP 543 integrated the final API into JDK 28 early-access, but JDK 28 was not yet GA at the time of writing. Because the API changes across previews, the examples in this article are explicitly tied to JDK 25.

> **Preview note:** StructuredTaskScope in Java 25 is not a final API. To compile and run the examples, preview must be enabled on both the compiler and JVM. Do not take old examples using constructors or ShutdownOnFailure/ShutdownOnSuccess classes from previous previews and apply them to JDK 25.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain Structured Concurrency and why a subtask's lifecycle needs to be tied to its parent task.
2. Distinguish structured concurrency from creating threads, ExecutorService, Future, and CompletableFuture in an ad-hoc manner.
3. Describe the roles of StructuredTaskScope, fork, join, close, Subtask, and Joiner.
4. Write a Java 25 program using StructuredTaskScope.open() inside try-with-resources.
5. Choose the appropriate result-waiting policy: all succeed, await all tasks, or take the first successful result.
6. Understand how a failure in one subtask can trigger cancellation for the remaining subtasks.
7. Write subtasks that respond to interruption and release resources.
8. Configure scope name, ThreadFactory, and timeout.
9. Understand that virtual threads are used by default and how ScopedValue is propagated into subtasks.
10. Recognize the limitations of Structured Concurrency: it does not automatically roll back side effects, does not throttle system load, and does not automatically speed up CPU-bound code.
11. Distinguish the Java 25 API from changes in JDK 26, 27, and JDK 28.
12. Evaluate when to adopt Structured Concurrency in a Java/Spring Boot service.

## 2. What Problem Does Structured Concurrency Solve?

Consider a request that fetches dashboard data. The request needs to call three independent services:

- User service returns the user profile.
- Order service returns recent orders.
- Recommendation service returns a list of suggestions.

If called sequentially, wait time is roughly the sum of the three calls. If run concurrently, wait time can be close to the slowest call. However, when running concurrently, the program must manage situations such as:

- One task completes while the other two are still running.
- One task fails while the remaining tasks are no longer needed.
- The parent request times out or is cancelled.
- A subtask blocks and fails to respond to interruption.
- The parent thread wants to return a response while child threads are still using resources.

With unstructured concurrency, developers often have to manually store Futures, call cancel, handle exceptions, and make sure no tasks are leaked. As the number of branches grows, lifecycle relationships become hard to track.

Structured Concurrency puts related tasks into a **scope**. The scope is where the group of tasks starts, coordinates, and terminates. The parent task proceeds only after the join policy is satisfied; when the scope closes, child threads created by the scope must finish before the parent flow leaves the try-with-resources block.

~~~mermaid
flowchart TD
    P["Request / parent task"] --> S["StructuredTaskScope"]
    S --> A["Subtask: User"]
    S --> B["Subtask: Orders"]
    S --> C["Subtask: Recommendations"]
    A --> J["join(): apply completion policy"]
    B --> J
    C --> J
    J --> R["Aggregate results"]
    R --> X["close(): close scope"]
    X --> O["Parent task continues"]
~~~

### 2.1. A Scope Resembles the Scope of try-with-resources

A scope can be understood as a resource representing a group of concurrent work:

- Open the scope to begin a unit of work.
- Fork subtasks within the scope.
- Join to wait for results according to a chosen policy.
- Read results after joining.
- Close the scope to ensure child threads have finished.

This model makes concurrency structure explicit in code. A reader can look at a block of statements and determine which tasks belong to the same request, where errors are handled, and when child threads must terminate.

## 3. StructuredTaskScope in Java 25

In Java 25, **StructuredTaskScope** is a preview sealed interface in package **java.util.concurrent**. Scopes are opened using static factory methods rather than instantiated via public constructors.

Key components:

| Component | Role |
|---|---|
| StructuredTaskScope.open() | Opens a scope with the default policy |
| StructuredTaskScope.open(Joiner) | Opens a scope with a custom coordination policy |
| fork(Callable) | Runs a subtask that returns a result |
| fork(Runnable) | Runs a subtask that does not return a result |
| join() | Waits according to the scope's policy and returns the aggregated result |
| close() | Closes the scope, cancels incomplete tasks, and waits for child threads to finish |
| StructuredTaskScope.Subtask | Represents a subtask |
| StructuredTaskScope.Joiner | Defines the policy for handling subtask completions |
| StructuredTaskScope.Configuration | Configures thread factory, scope name, and timeout |

By default, each call to fork creates a **virtual thread** to execute the subtask. The scope can be configured with a different ThreadFactory when thread observability or control is needed.

### 3.1. Basic Lifecycle

A Java 25 scope has a typical sequence:

1. The current thread calls open() and becomes the owner of the scope.
2. The owner calls fork() to create subtasks.
3. Subtasks run concurrently on separate threads.
4. The owner calls join() to wait for the completion policy.
5. The owner reads results from join() or Subtask.get().
6. The try block exits and close() is called automatically.

~~~mermaid
sequenceDiagram
    participant O as Owner thread
    participant S as StructuredTaskScope
    participant T1 as Subtask 1
    participant T2 as Subtask 2

    O->>S: open()
    O->>S: fork(task1)
    S->>T1: start virtual thread
    O->>S: fork(task2)
    S->>T2: start virtual thread
    O->>S: join()
    T1-->>S: result / failure
    T2-->>S: result / failure
    S-->>O: join outcome
    O->>O: read results
    O->>S: close() via try-with-resources
    S-->>O: guarantee child threads have finished
~~~

## 4. First Example: Running Independent Tasks Concurrently

Suppose a dashboard page needs a user profile and order statistics. The two calls are independent and can execute concurrently.

~~~java
import java.util.concurrent.StructuredTaskScope;

record UserProfile(String id, String displayName) {}
record OrderSummary(long orderCount, long totalAmount) {}
record Dashboard(UserProfile user, OrderSummary orders) {}

class DashboardService {

    Dashboard loadDashboard(String userId)
            throws InterruptedException {

        try (var scope = StructuredTaskScope.open()) {
            var userTask = scope.fork(
                    () -> fetchUserProfile(userId));

            var orderTask = scope.fork(
                    () -> fetchOrderSummary(userId));

            // Default policy: wait for all to succeed,
            // if one subtask fails, cancel the remaining subtasks.
            scope.join();

            return new Dashboard(
                    userTask.get(),
                    orderTask.get());
        }
    }

    private UserProfile fetchUserProfile(String userId) {
        // Call User service
        return new UserProfile(userId, "An");
    }

    private OrderSummary fetchOrderSummary(String userId) {
        // Call Order service
        return new OrderSummary(12, 4_500_000);
    }
}
~~~

**Explanation:**

- open() opens a scope with the default policy.
- Each fork() creates a subtask on a new virtual thread.
- Both calls can proceed concurrently.
- join() waits for subtasks according to the default policy.
- Once join succeeds, get() retrieves the result of each subtask.
- When the try block ends, close() is invoked to close the scope.

By default, open() uses a policy that waits for all subtasks to succeed. If one subtask fails, the scope is cancelled, remaining subtasks are interrupted, and join() throws StructuredTaskScope.FailedException.

### 4.1. Why Must join Be Called Before Retrieving Results?

In Java 25, Subtask.get() may only be called by the owner after the scope has joined and the subtask has completed successfully. Calling get() before join or when the subtask is not in a successful state will be rejected by the API.

Correct sequence:

~~~java
try (var scope = StructuredTaskScope.open()) {
    var first = scope.fork(() -> loadFirst());
    var second = scope.fork(() -> loadSecond());

    scope.join();

    Result a = first.get();
    Result b = second.get();
}
~~~

Do not use Subtask.get() as a waiting method like Future.get(). Waiting and coordination belong to join(); get() only reads the result after the scope's policy has completed.

## 5. Completion Policies with Joiner

Not every task needs to wait for all subtasks in the same way. Java 25 provides StructuredTaskScope.Joiner to define the coordination policy.

| Joiner | Behavior of join() | When Appropriate |
|---|---|---|
| awaitAllSuccessfulOrThrow() | Waits for all to succeed; cancels scope and throws on a subtask failure | Need results from multiple subtasks of different types |
| allSuccessfulOrThrow() | Returns a stream of subtasks if all succeed; cancels scope and throws on failure | Subtasks have the same result type |
| anySuccessfulResultOrThrow() | Returns the result of the first successful subtask; cancels the rest; throws if all fail | Calling multiple replicas/providers and only one result is needed |
| awaitAll() | Waits for all subtasks to finish, without automatically cancelling scope or throwing just because a subtask failed | Want to collect and handle each status manually |

The names and return types in the table are the Java 25 API. Some names and result types changed in later JDK releases.

### 5.1. Default: All Must Succeed

When using:

~~~java
try (var scope = StructuredTaskScope.open()) {
    var user = scope.fork(() -> fetchUser());
    var orders = scope.fork(() -> fetchOrders());

    scope.join();

    return new Dashboard(user.get(), orders.get());
}
~~~

join() returns null when all subtasks succeed. If a subtask fails, join() throws StructuredTaskScope.FailedException; the failed subtask's exception is set as the cause.

### 5.2. Waiting for All Results of the Same Type

When multiple subtasks return the same type, you can use allSuccessfulOrThrow():

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

List<String> searchAll(List<String> indexes, String query)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner
                    .<String>allSuccessfulOrThrow())) {

        indexes.forEach(index ->
                scope.fork(() -> search(index, query)));

        return scope.join()
                .map(StructuredTaskScope.Subtask::get)
                .toList();
    }
}
~~~

In Java 25, join() on allSuccessfulOrThrow() returns a stream of Subtasks. Each subtask's result is obtained via Subtask.get().

If one subtask fails, the scope is cancelled and join() throws FailedException. This Joiner is appropriate when all results are required and share the same data type.

### 5.3. Taking the First Successful Result

Another case is querying multiple replicas or data providers. Only one successful result is needed:

~~~java
import java.util.concurrent.StructuredTaskScope;

String fetchFromAnyProvider(String key)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner
                    .<String>anySuccessfulResultOrThrow())) {

        scope.fork(() -> providerA.read(key));
        scope.fork(() -> providerB.read(key));
        scope.fork(() -> providerC.read(key));

        return scope.join();
    }
}
~~~

anySuccessfulResultOrThrow() returns the result from the first subtask to complete successfully. Once a result is obtained, Joiner cancels the scope and interrupts the remaining subtasks. If all subtasks fail, join() throws FailedException.

Do not use this policy if all results must be aggregated or if the tasks have side effects that must complete.

### 5.4. Waiting for All While Handling Failures Manually

awaitAll() waits for all subtasks to finish without automatically cancelling the scope when one subtask fails. The owner can inspect each status after join:

~~~java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAll())) {

    var profile = scope.fork(() -> fetchProfile());
    var orders = scope.fork(() -> fetchOrders());
    var recommendations = scope.fork(() -> fetchRecommendations());

    scope.join();

    if (profile.state() == StructuredTaskScope.Subtask.State.SUCCESS) {
        useProfile(profile.get());
    }

    if (orders.state() == StructuredTaskScope.Subtask.State.FAILED) {
        logFailure(orders.exception());
    }

    if (recommendations.state() == StructuredTaskScope.Subtask.State.SUCCESS) {
        useRecommendations(recommendations.get());
    }
}
~~~

This policy is useful when each result can succeed or fail independently and the application wants to apply custom fallbacks. Check Subtask.state() before calling get() or exception().

### 5.5. Designing a Custom Joiner

Java 25 lets you implement StructuredTaskScope.Joiner<T,R> when built-in policies do not meet your requirements.

Main callbacks:

- onFork(Subtask) is called when the owner forks a subtask.
- onComplete(Subtask) is called when a subtask completes successfully or fails.
- result() produces the final result or throws an exception for join().

onFork and onComplete return a boolean; returning true asks the scope to cancel the remaining subtasks. Completion callbacks can be called concurrently by multiple threads, so a Joiner implementation must be thread-safe.

Create a new Joiner for each scope. Do not share a mutable Joiner instance across multiple scopes and do not put complex business logic into Joiner; keep Joiner focused on coordination policy while the owner handles business logic after joining.

## 6. How Errors and Cancellation Propagate

A key goal of Structured Concurrency is handling errors across a group of tasks as a single unit of work.

With awaitAllSuccessfulOrThrow() or the default policy:

1. A subtask throws an exception.
2. Joiner detects the failed subtask.
3. The scope is cancelled.
4. Threads running other subtasks are interrupted.
5. join() wakes up and throws StructuredTaskScope.FailedException.
6. The owner handles the cause and closes the scope.

~~~mermaid
sequenceDiagram
    participant O as Owner
    participant S as Scope
    participant A as Subtask A
    participant B as Subtask B

    O->>S: fork A and B
    S->>A: run A
    S->>B: run B
    A-->>S: fails
    S->>B: interrupt B
    S-->>O: join() throws FailedException
    O->>S: close()
    B-->>S: finishes after handling interrupt
    S-->>O: close() completes
~~~

### 6.1. Cancellation Is Not Forcible Thread Termination

Cancellation in Structured Concurrency relies primarily on interruption. The JVM does not forcibly stop an arbitrarily running thread. Subtasks must cooperate with the interrupt mechanism:

- Interruptible blocking APIs must be used properly.
- If InterruptedException is caught, it should usually be propagated out or the interrupt status restored when propagation is not possible.
- Long computational loops should check Thread.currentThread().isInterrupted().
- Open resources such as streams, sockets, or files must be closed with try-with-resources.
- Do not ignore interruption just to finish work when the parent has already cancelled.

Example of a CPU-bound task that checks for interruption:

~~~java
long calculate(long limit) throws InterruptedException {
    long total = 0;

    for (long i = 0; i < limit; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }
        total += expensiveStep(i);
    }

    return total;
}
~~~

If a subtask calls an API that does not respond to interruption, the scope may have to wait a very long time when closing. The Java 25 documentation explicitly states that close() always waits for subtask-executing threads to finish, even if the scope was cancelled.

### 6.2. Do Not Swallow Interruption

The following handling pattern is dangerous:

~~~java
try {
    callRemoteService();
} catch (InterruptedException e) {
    // Ignore and keep working
}
~~~

When the parent has cancelled the scope, ignoring an interrupt causes the subtask to keep consuming resources and delays close().

If the current method cannot declare InterruptedException, you can restore the interrupt status and convert the failure into an appropriate exception:

~~~java
try {
    callRemoteService();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Operation interrupted", e);
}
~~~

Choose handling according to the API and caller contract; do not turn interruption into a normal business error and keep running.

### 6.3. Cancellation Does Not Roll Back Side Effects

Suppose a subtask already sent a payment request and the scope is subsequently cancelled. Interruption cannot automatically undo a transaction that has already been accepted by the payment system.

Structured Concurrency manages thread lifecycles and result coordination; it does not provide transaction semantics for distributed systems. For operations with side effects, you must separately design idempotency keys, timeouts, transaction states, and reconciliation workflows.

## 7. Scope Ownership and Structural Rules

Java 25 enforces rules to ensure scopes are used in a structured manner:

- Only the owner thread that opened the scope may call fork, join, and close.
- Do not call fork after calling join.
- In Java 25, join() may only be called once on a scope.
- After forking subtasks, the owner must call join() before the scope closes normally.
- Subtask.get() may only be called after join when the subtask succeeded.
- Subtask.exception() may only be called after join when the subtask failed.
- Nested scopes must be closed in the reverse order in which they were opened.

If the owner leaves the try block after forking without calling join, the scope is cancelled and close() waits for child threads to finish; afterward the API reports a structural misuse error. Do not rely on close() as a substitute for join().

### 7.1. Nested Scopes

A subtask can open its own scope to fork smaller subtasks. This forms a tree of tasks:

~~~mermaid
flowchart TD
    R["Request"] --> A["Scope: Dashboard"]
    A --> B["Subtask: Profile"]
    A --> C["Subtask: Orders"]
    B --> D["Scope: Profile details"]
    D --> E["Subtask: Account"]
    D --> F["Subtask: Preferences"]
~~~

Each scope is responsible for the lifecycle of the subtasks it directly creates. When a parent scope closes, child scopes must be closed in proper structured order; otherwise, the API may detect StructureViolationException.

Do not pass a scope to multiple components so they arbitrarily fork or close it. Keep ownership in the coordinating method and pass results or business interfaces to other layers.

## 8. Scope Configuration: Name, Thread Factory, and Timeout

Java 25 defaults:

- Scope has no name.
- Thread factory creates unnamed virtual threads for each subtask.
- No timeout.
- Current scoped-value bindings are captured when the scope is opened and inherited by child threads.

Configuration can be changed via the open(Joiner, Function<Configuration, Configuration>) overload.

### 8.1. Naming the Scope for Observability

A scope name helps identify a group of work when inspecting thread dumps or management tools:

~~~java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow(),
        config -> config.withName("dashboard-request"))) {

    scope.fork(() -> fetchProfile());
    scope.fork(() -> fetchOrders());

    scope.join();
}
~~~

Names should describe the operation or task group, avoiding user IDs, tokens, or sensitive data.

### 8.2. Setting a Scope Timeout

Java 25 allows configuring a timeout using Duration:

~~~java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow(),
        config -> config
                .withName("dashboard-request")
                .withTimeout(Duration.ofSeconds(2)))) {

    var profile = scope.fork(() -> fetchProfile());
    var orders = scope.fork(() -> fetchOrders());

    scope.join();

    return new Dashboard(profile.get(), orders.get());

} catch (StructuredTaskScope.TimeoutException e) {
    return Dashboard.unavailable();
}
~~~

Place this snippet inside a method declaring `throws InterruptedException`; the example omits the method declaration to focus on scope and timeout configuration.

The timeout starts counting from when the scope is opened, not from when the owner calls join(). Therefore, open the scope close to when tasks are forked; avoid creating the scope too early and doing unrelated work before forking.

When the timeout expires, the scope is cancelled and threads running subtasks are interrupted. join() throws StructuredTaskScope.TimeoutException. close() still waits for child threads to finish, so a timeout does not guarantee the method returns immediately if a subtask does not respond to interrupts.

### 8.3. Customizing ThreadFactory

The scope creates virtual threads by default. You can pass a ThreadFactory to name threads or configure handlers:

~~~java
var factory = Thread.ofVirtual()
        .name("dashboard-task-", 0)
        .factory();

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow(),
        config -> config
                .withName("dashboard")
                .withThreadFactory(factory))) {

    scope.fork(() -> fetchProfile());
    scope.fork(() -> fetchOrders());
    scope.join();
}
~~~

ThreadFactory creates threads for forked subtasks. It does not turn the scope into a queued executor pool or limit concurrency. If you need to cap the number of calls to a dependency, use a bulkhead/semaphore mechanism or a separate fan-out limit.

## 9. Structured Concurrency and Virtual Threads

Structured Concurrency and virtual threads complement each other but solve two different problems:

- **Virtual threads** make it possible to create lighter threads for tasks that block frequently.
- **Structured Concurrency** organizes parent–child relationships, lifecycle, cancellation, and outcomes of tasks.

Java 25 defaults to using a virtual thread for each forked subtask. This fits blocking I/O calls such as HTTP, appropriately supported JDBC drivers, or file reads.

### 9.1. Virtual Threads Do Not Automatically Speed Up CPU-Bound Work

If a subtask performs heavy computation, it still requires CPU. Virtual threads do not create extra CPU processing capacity. Creating thousands of CPU-bound subtasks can increase context switching, queueing, and resource contention.

For CPU-bound work:

- Choose the number of concurrent tasks based on CPU quota and available cores.
- Use appropriate work-splitting algorithms and bounded parallelism mechanisms.
- Measure throughput, CPU saturation, and latency.
- Do not create an unbounded number of subtasks just because virtual threads are lightweight.

### 9.2. Virtual Threads Do Not Replace Connection Pools or Rate Limits

A service may create thousands of virtual threads, yet a database only allows a finite number of connections. If every subtask acquires a connection concurrently, queueing and timeouts can spike.

Structured Concurrency does not automatically limit the number of requests to a database, API provider, or message broker. It must be combined with bounded connection pools, semaphores/bulkheads, rate limits, admission control, appropriate timeouts, and bounded retries.

## 10. Propagating Context with ScopedValue

StructuredTaskScope integrates with ScopedValue. When a scope is opened, current scoped-value bindings are captured and inherited into threads running subtasks. This is useful for immutable context such as request ID, tenant context, authenticated user principal, correlation metadata, or locale.

Illustrative example:

~~~java
static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

Dashboard handleRequest(String requestId) throws InterruptedException {
    return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(() -> {
                log("profile task, request=" + REQUEST_ID.get());
                return fetchProfile();
            });

            var orders = scope.fork(() -> {
                log("orders task, request=" + REQUEST_ID.get());
                return fetchOrders();
            });

            scope.join();
            return new Dashboard(profile.get(), orders.get());
        }
    });
}
~~~

This is an example of the context propagation idea; in real applications, design exception boundaries appropriate for external calling APIs.

### 10.1. Why Must the Scope Be Opened Inside the Binding?

A scope captures scoped-value bindings at the moment the scope is opened. If the scope is created before binding the request context, child threads do not automatically receive bindings established afterward.

Placing StructuredTaskScope.open() inside the scope of ScopedValue.where(...).run(...) ensures subtasks inherit the intended context. Nested scopes also inherit the bindings present at the time each scope is opened.

Do not use ScopedValue to pass mutable shared state or unnecessary secrets. Inherited bindings assist with context propagation; they do not replace access control, encryption, or authentication.

## 11. Comparison with ExecutorService, Future, and CompletableFuture

Existing concurrency APIs remain useful; Structured Concurrency adds a lifecycle organization model.

| Criterion | ExecutorService/Future | CompletableFuture | StructuredTaskScope |
|---|---|---|---|
| Task creation | Submit to executor | Create async stages and callbacks | Fork subtasks inside a scope |
| Parent–child relationship | Not enforced by lexical structure | Composable, but lifecycle relationships are not naturally scoped | Scope explicitly represents the subtask group |
| Waiting for results | get() or join() on each future | join()/composition on stages | Single scope.join() per Joiner |
| Error handling | Caller manually aggregates/cancels | Uses exceptional stages/handlers | Joiner defines completion and cancellation policy |
| Cancellation | Usually must cancel each future individually | Propagation depends on graph and API | Scope cancels running subtasks per policy |
| Scope termination | Executor has its own lifecycle | Stage graph may continue | close() waits for child threads to finish |
| Default thread creation | Depends on executor | Depends on executor/async facility | Virtual thread per subtask |

Structured Concurrency fits when a parent operation splits into related subtasks and needs their results before proceeding. ExecutorService remains suitable for long-lived worker pools, job queues, background consumers, and tasks submitted independently of the current request.

### 11.1. Do Not Replace Every CompletableFuture with StructuredTaskScope

A CompletableFuture pipeline can describe many interdependent stages, callbacks, and asynchronous compositions. StructuredTaskScope is better suited when you need a group of tasks whose lifecycle is bound to a parent operation with a clear coordination point.

Choose the API based on the work model, not on which API is newer.

## 12. Practical Example: Fan-out in a Spring Boot Service

A data-aggregating endpoint can call multiple dependencies concurrently:

~~~java
@Service
class CustomerOverviewService {

    private final ProfileClient profileClient;
    private final OrderClient orderClient;
    private final RewardClient rewardClient;

    CustomerOverviewService(
            ProfileClient profileClient,
            OrderClient orderClient,
            RewardClient rewardClient) {
        this.profileClient = profileClient;
        this.orderClient = orderClient;
        this.rewardClient = rewardClient;
    }

    CustomerOverview load(String customerId)
            throws InterruptedException {

        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(
                    () -> profileClient.getProfile(customerId));

            var orders = scope.fork(
                    () -> orderClient.getRecentOrders(customerId));

            var rewards = scope.fork(
                    () -> rewardClient.getBalance(customerId));

            scope.join();

            return new CustomerOverview(
                    profile.get(),
                    orders.get(),
                    rewards.get());
        }
    }
}
~~~

This is an illustrative coordination example. When integrating into Spring Boot, check:

- Whether Spring beans called from virtual threads support the current access pattern.
- Whether the transaction context is designed appropriately for new threads.
- Whether security/request context is propagated via ScopedValue or an appropriate context propagation mechanism.
- Whether the HTTP client, JDBC driver, and dependencies respond to interruption.
- Whether the scope timeout aligns with individual dependency timeouts and the HTTP request timeout.
- Whether connection pools and downstream services have enough capacity for concurrent fan-out.

Do not assume a transaction opened on the parent thread will automatically become a shared transaction for every subtask. Each subtask may run on a different thread and requires explicit transaction boundaries per framework rules.

## 13. Choosing a Policy by Business Problem

| Problem | Suggested Joiner in Java 25 | Reason |
|---|---|---|
| Fetch profile and orders; missing one part fails the request | awaitAllSuccessfulOrThrow() or open() | All results are required |
| Fetch data from three replicas, only one valid result needed | anySuccessfulResultOrThrow() | Can return early once one replica succeeds |
| Run multiple computations of the same type and aggregate all | allSuccessfulOrThrow() | join() returns a stream of subtasks |
| Collect all results to apply individual fallbacks | awaitAll() | Owner manually inspects each subtask's status |
| Run tasks belonging to the same request with a deadline | Appropriate Joiner + Configuration.withTimeout() | Scope has a time limit and cancellation |

A Joiner should reflect the actual requirements of the operation. If the business logic needs all results, do not use a first-success policy just to reduce latency. If only one successful replica is needed, do not wait for all replicas to complete.

## 14. Limitations to Understand Before Adopting

Structured Concurrency helps manage lifecycles and errors, but it does not solve all concurrency problems.

### 14.1. Does Not Guarantee Tasks Finish Simultaneously

Subtasks run concurrently, but scheduling depends on the JVM and operating system. join() waits according to the policy; it does not make tasks have identical execution times.

### 14.2. Does Not Automatically Limit Subtask Count

A loop calling fork() hundreds of thousands of times can put pressure on memory, downstream services, and the scheduler. Limit fan-out or split into batches.

### 14.3. Does Not Automatically Recover Side Effects

If a subtask has already written to a database or sent a message, cancellation does not roll back those changes. Use transactions, idempotency, and compensation as required by business logic.

### 14.4. Does Not Guarantee Tasks Always Stop Quickly

Scope close waits for child threads to finish. A subtask that does not cooperate with interruption can hold the parent request longer than the expected timeout.

### 14.5. Does Not Replace Message Queues and Background Workers

Tasks that need to outlive a request, be retried independently, persisted, or run on a schedule should be managed by a job queue, scheduler, or worker service. Do not put unbounded background tasks inside an HTTP request's scope.

### 14.6. Does Not Turn CPU-Bound Work into Non-Blocking Work

Virtual threads do not make heavy CPU calculations run faster. Use bounded concurrency and benchmark on real workloads.

## 15. Observing and Debugging Scopes

A benefit of Structured Concurrency is that parent–child thread structure is easier to observe.

### 15.1. Naming the Scope

Use Configuration.withName() to name a scope. A short, meaningful name helps distinguish work groups when viewing thread dumps or administrative diagnostics.

### 15.2. Using jcmd to View Thread Dumps

The JDK provides thread dump diagnostics via jcmd. Thread dumps can display the structure associated with scopes and virtual threads executing subtasks.

When investigating a hung request, check:

- Where is the owner thread; is it waiting inside join()?
- Which subtasks are still running?
- Are child threads waiting on a socket, monitor, or database?
- Is any subtask unresponsive to interruption?
- Does the scope have a name to trace by operation?

### 15.3. Do Not Log Entire Sensitive Contexts

Scope names, thread names, and custom log fields can appear in logs/diagnostic output. Avoid putting access tokens, session cookies, emails, or personal data into scope names and thread names.

## 16. API Status and Differences Across JDKs

Structured Concurrency has undergone several preview rounds. This is why older examples may fail to compile on JDK 25 or newer.

| JDK | JEP | Status | Key Point |
|---|---|---|---|
| 19–20 | JEP 428/437 | Incubator | Initial API in incubator module |
| 21 | JEP 453 | Preview 1 | API in java.util.concurrent |
| 22 | JEP 462 | Preview 2 | Continued refinement |
| 23 | JEP 480 | Preview 3 | Maintained API direction |
| 24 | JEP 499 | Preview 4 | Before major changes in JDK 25 |
| 25 | JEP 505 | Preview 5 | open() factory, Joiner, Subtask; examples in this article use this version |
| 26 | JEP 525 | Preview 6 | Continued changes to policy, timeout, and result types |
| 27 | JEP 533 | Preview 7 | Continued changes to exception types and Joiner API |
| 28 | JEP 543 | Final integrated into JDK 28 early-access | Final API keeps the shape from JDK 27; JDK 28 not yet GA at time of writing |

### 16.1. Avoid Examples from Older Previews

Older examples may use direct constructors of StructuredTaskScope, ShutdownOnFailure or ShutdownOnSuccess classes, or Future as the return type of fork. That is not the Java 25 API shape used in this article.

With JDK 25, use the static factory open(), Joiner, and StructuredTaskScope.Subtask.

### 16.2. Do Not Copy Java 25 Examples As-Is to JDK 26/27/28

Later releases continued changing Joiner names, result types, and how exceptions are represented. Java 25 examples may require edits when moving to JDK 26/27 or the final API in JDK 28.

For JDK 28 early-access, JEP 543 integrated Structured Concurrency as a final API. However, when writing new code for a specific toolchain, consult the Javadoc of that exact JDK and verify the signatures of StructuredTaskScope, Joiner, Subtask, and the exceptions thrown by join().

## 17. Compiling and Running Structured Concurrency on Java 25

Because JEP 505 is a preview feature, preview must be enabled at both compile time and runtime.

Compile:

~~~bash
javac --release 25 --enable-preview -d out DashboardService.java
~~~

Run:

~~~bash
java --enable-preview -cp out com.example.DashboardApplication
~~~

With Maven or Gradle, configure compiler release 25 and enable preview for compiler/test/runtime tasks. Do not only enable preview on the compiler and then run the application without the corresponding JVM option.

### 17.1. Preview Is Tied to a Specific JDK Version

Preview APIs are designed for experimentation and feedback. A class file compiled with JDK 25 preview cannot be treated as a shared preview artifact across all other JDKs. Compile and run using the matching release when testing preview features.

### 17.2. When Upgrading

When moving from Java 25 to Java 27 or Java 28:

1. Read the JEP and Javadoc of the target release.
2. Compare the StructuredTaskScope, Joiner, Subtask, and exception APIs.
3. Remove preview flags only when the target release provides the final API.
4. Update error handling and timeouts according to the target API.
5. Recompile the entire module and run cancellation/timeout/failure tests.
6. Check whether libraries or frameworks use this preview API.

Do not remove --enable-preview just because the JEP has been finalized on the development branch; only remove the flag when the GA JDK or target build your project actually uses provides the final API.

## 18. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| StructuredTaskScope is not recognized | Missing preview flag or using the wrong JDK release | Use JDK 25 and enable preview at compiler/runtime |
| ShutdownOnFailure example does not compile | Code belongs to an older preview API | Switch to JDK 25's open() and Joiner |
| Subtask.get() throws state error | Called before join or subtask did not succeed | Join first, check state, then call get |
| join() throws FailedException | A subtask failed under a fail-fast policy | Inspect cause and check the subtask |
| Scope takes a very long time to close | Subtask does not respond to interruption or is in an uninterruptible blocking call | Check blocking APIs, timeouts, and cleanup |
| Child thread continues running after parent request is cancelled | Subtask swallowed interrupt or side effect was already sent externally | Respect interrupts, downstream timeouts, and idempotency |
| Request timed out but close() has not returned | Scope must still wait for child threads to finish | Fix subtask to stop cooperatively |
| One subtask ruins all results | Using a fail-fast Joiner when business logic needs partial results | Choose awaitAll() and handle statuses individually |
| Too many virtual threads created | Unbounded fan-out | Limit subtask count, use bulkhead/semaphore |
| CPU spikes during concurrent execution | CPU-bound work or excessive concurrency | Bound concurrency level and benchmark |
| Context missing in subtask | Scope opened outside ScopedValue binding scope | Open scope inside the binding |
| WrongThreadException or structure error | Thread other than owner called fork/join/close or scopes closed out of order | Keep scope ownership on owner and close in nested order |
| Code runs on JDK 25 but fails on JDK 27/28 | Preview API changed across releases | Consult target JDK Javadoc and update Joiner/exceptions |

## 19. Hands-on Exercises

**Exercise 1 — Fan-out request:** write a method that fetches a user profile and orders using two subtasks. Use open(), fork(), join(), and Subtask.get().

**Exercise 2 — Failure propagation:** make one subtask throw an exception. Observe FailedException, cause, and the other subtask receiving an interruption.

**Exercise 3 — Interruption cooperation:** write a long-looping task and add an interrupt check. Cancel the scope and verify the child thread terminates.

**Exercise 4 — First successful result:** simulate three replicas. Use Joiner.anySuccessfulResultOrThrow() and verify the remaining subtasks are cancelled after the first result arrives.

**Exercise 5 — All results:** run a set of same-type tasks with allSuccessfulOrThrow(). Obtain the stream of Subtasks and convert it into a list of results.

**Exercise 6 — Partial results:** use awaitAll() to wait for all tasks and then inspect each subtask's state. Design a fallback when one dependency fails.

**Exercise 7 — Timeout:** configure a two-second scope timeout. Create a slow subtask, observe cancellation, and handle StructuredTaskScope.TimeoutException.

**Exercise 8 — ScopedValue:** bind a request ID before opening the scope. Read the request ID from two subtasks and verify context inheritance.

**Exercise 9 — Nested scopes:** create a subtask that opens a child scope to call two other dependencies. Observe the parent–child structure in a thread dump.

**Exercise 10 — Limiting fan-out:** create a workload calling many dependencies. Add a semaphore/bulkhead to limit concurrency and measure throughput/latency.

**Exercise 11 — API comparison:** write the same problem using ExecutorService and StructuredTaskScope. Compare cancellation, error propagation, and where lifecycle is managed.

**Exercise 12 — Upgrading JDK:** compare JDK 25 preview with JDK 27 preview or JDK 28 early-access. Document API differences and update code according to the corresponding Javadoc.

## 20. Completion Checklist

- [ ] Explain what Structured Concurrency is and the lifecycle problem it solves.
- [ ] Know that Java 25 uses JEP 505, fifth preview.
- [ ] Properly use StructuredTaskScope.open() instead of old constructors/APIs.
- [ ] Use fork() to create subtasks and join() to coordinate.
- [ ] Read results via Subtask.get() after join succeeds.
- [ ] Understand the default policy and built-in Joiners.
- [ ] Know when to use awaitAllSuccessfulOrThrow, allSuccessfulOrThrow, anySuccessfulResultOrThrow, and awaitAll.
- [ ] Understand FailedException, timeout, and cancellation in Java 25.
- [ ] Know that only the owner thread may fork/join/close.
- [ ] Use try-with-resources to close scopes.
- [ ] Write subtasks that respond to interruption and release resources.
- [ ] Understand that close waits for child threads to finish and cancellation is not forcible termination.
- [ ] Do not treat cancellation as a transaction or side-effect rollback.
- [ ] Know virtual threads are the default but do not automatically bound concurrency.
- [ ] Configure scope name, ThreadFactory, and timeout when needed.
- [ ] Understand that ScopedValue bindings are inherited into subtasks.
- [ ] Know how to enable preview at both compile time and runtime on JDK 25.
- [ ] Recognize API differences across JDK 25, 26, 27, and JDK 28.
- [ ] Have a testing strategy for failure, timeout, interruption, and upgrades.

## Official References

- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): design and preview status in JDK 25.
- [Java SE 25 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): open, fork, join, close API, ownership, and exceptions.
- [Java SE 25 — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): built-in policies and how to implement Joiner.
- [Java SE 25 — StructuredTaskScope.Configuration](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html): configuring ThreadFactory, scope name, and timeout.
- [Java SE 25 — ScopedValue.Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): binding scoped values with run() or call() and how exceptions propagate to the caller.
- [Oracle Java 25 — Structured Concurrency](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): guide to using scopes, Joiner, and examples.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): context propagation and integration with virtual threads/structured concurrency.
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): adjustments in JDK 26.
- [Oracle JDK 27 Release Notes — Structured Concurrency (Seventh Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): preview status in JDK 27.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): API changes in JDK 27.
- [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543): final API integrated into JDK 28.
- [OpenJDK review — Implement JEP 543](https://mail-archive.com/core-libs-dev%40openjdk.org/msg75715.html): confirmation of removing preview annotations and updating @since for JDK 28.

## Conclusion

**Structured Concurrency turns a group of concurrent tasks into a single unit of work with a clear lifecycle and completion policy.** In Java 25, StructuredTaskScope provides open, fork, join, close, Subtask, and Joiner; by default, subtasks run on virtual threads, failures can trigger cancellation, and the scope does not close before child threads finish.

When applying it, choose a Joiner matching business requirements, write subtasks that cooperate with interruption, set appropriate timeouts, and bound fan-out according to dependency capacity. Remember that Structured Concurrency manages thread lifecycles; it does not automatically roll back side effects or limit external resources. The Java 25 API remains preview; JDK 27 continues with the seventh preview, while JEP 543 has been integrated as final in JDK 28 early-access. **Use the API matching your target JDK and test cancellation, failures, and timeouts before putting it into operation.**
