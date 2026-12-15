# Scope and Fifth Preview Status of Structured Concurrency in JDK 25

## 1. Objectives and Context

A request in a server application often needs to call multiple services or read from multiple data sources simultaneously. If each task is launched independently using threads, executors, or futures, the code must manually manage when to wait, cancel remaining tasks, propagate errors, and ensure no tasks continue running after the parent request has ended. When one branch fails, other branches may keep running even though their results are no longer used.

**Structured Concurrency** organizes concurrent tasks into a tree with a parent–child relationship and a clear lifecycle. A parent task opens a **scope**, launches **subtasks**, waits for results according to a policy, handles the outcome, and then closes the scope. The scope does not complete until the child threads have finished. This organization aligns cancellation, error handling, and thread observability with the boundaries of the business unit of work.

In **Java 25**, Structured Concurrency is proposed via **JEP 505 – Structured Concurrency (Fifth Preview)**. The API resides in **java.util.concurrent** under the name **StructuredTaskScope**. This is a **preview API**, not a stable Java SE API in JDK 25.

The article **Scope and Fifth Preview Status of Structured Concurrency in JDK 25**, part of the **Structured Concurrency** chapter of the **JAVA_VERSION_JAVA25** track, focuses on:

1. The task/subtask, scope, fork, join, and close model.
2. The scope of changes in JEP 505 compared to the fourth preview in JDK 24.
3. Completion and task cancellation policies via Joiner.
4. Configuring timeout, thread factory, and scope name.
5. Error handling rules, interruption, and the limits of cancellation.
6. Interaction with virtual threads and ScopedValue.
7. How to compile/run preview code properly on JDK 25 and the API status in newer JDKs.

**Scope note:** the code examples in this article are written strictly according to the **JDK 25, JEP 505** API so learners understand the fifth preview. These are version-specific examples, not a recommendation to put a preview API into production systems that require long-term compatibility. The current status of the feature is updated in section 4.

## 2. What Problem Does Structured Concurrency Solve?

Suppose an endpoint needs to retrieve profile information, recent orders, and loyalty points. The three data sources are independent and can therefore be called concurrently:

~~~text
HTTP request
    |
    +-- load profile
    |
    +-- load recent orders
    |
    +-- load loyalty points
    |
    +-- combine results
~~~

If tasks with no lifecycle relationship are used, the parent code must manually track every handle, wait on each future, cancel the remaining futures on error, and handle the case where the request times out. A branch may continue running after the request has already returned an error.

Structured Concurrency treats the three calls above as **a single unit of work**:

~~~mermaid
flowchart TD
    A["Request task"] --> B["StructuredTaskScope"]
    B --> C["Subtask: profile"]
    B --> D["Subtask: orders"]
    B --> E["Subtask: loyalty"]
    C --> F["Joiner decides outcome"]
    D --> F
    E --> F
    F --> G["Return result or propagate failure"]
    G --> H["Close scope; all child threads finish"]
~~~

Main goals:

- **Structured lifecycle:** subtasks are created inside a scope and must finish before control flow leaves the scope.
- **Correlated cancellation:** when the policy requires cancellation, the scope prevents further forking and interrupts incomplete subtasks.
- **Centralized error handling:** the outcome of the subtask group is handled at join().
- **Better observability:** the parent–child relationship between tasks can be represented in thread dumps.
- **Virtual threads integration:** by default, the scope creates one virtual thread for each forked subtask.

Structured Concurrency does not replace every executor, queue, or message-processing mechanism. It is appropriate when a task can be split into subtasks that share a lifecycle relationship and must complete before the parent task proceeds.

## 3. The Scope Model: open → fork → join → process → close

The JDK 25 API uses StructuredTaskScope in try-with-resources:

~~~java
try (var scope = StructuredTaskScope.open()) {
    var first = scope.fork(() -> fetchFirst());
    var second = scope.fork(() -> fetchSecond());

    scope.join();

    return combine(first.get(), second.get());
}
~~~

| Step | API | Meaning |
| --- | --- | --- |
| Open scope | StructuredTaskScope.open(...) | Creates a scope owned by the current thread. |
| Create subtask | scope.fork(Callable) or scope.fork(Runnable) | Starts a new thread in the scope, a virtual thread by default. |
| Wait for outcome | scope.join() | Waits according to the selected Joiner's policy. |
| Read result | subtask.get() or the result returned by Joiner | Only read after join() completes and the subtask succeeded. |
| Close scope | close() invoked by try-with-resources | Cancels the scope if needed and waits for all child threads to finish. |

The **owner thread** is the thread that opened the scope. Only the owner may call fork, join, and close. Do not pass the scope to another thread so that thread calls fork or join on behalf of the owner.

Important rules:

- Must call join() after forking subtasks and before the scope closes. If the owner forks subtasks and closes the scope without joining, close() reports an error after closing the scope.
- Only call join() once.
- Do not call fork() after calling join().
- Only retrieve Subtask.get() after join() has completed and the subtask succeeded.
- Closing the scope waits for child threads to finish; leaving the block does not allow child threads to run independently outside the scope.

In JDK 25, StructuredTaskScope is a **sealed interface** and is created via the static factory open(...), not via a public constructor.

## 4. Preview Status: JDK 25 and Subsequent Releases

Structured Concurrency has gone through multiple rounds of design and preview. It is necessary to distinguish **the status of the API in JDK 25** from the latest status of the feature in later JDK releases.

| JDK | JEP | Status | Key Point |
| --- | --- | --- | --- |
| JDK 19 | JEP 428 | First Incubator | Experimental API in an incubator module. |
| JDK 20 | JEP 437 | Second Incubator | Continued development before moving to preview. |
| JDK 21 | JEP 453 | First Preview | API appeared in java.util.concurrent. |
| JDK 22 | JEP 462 | Second Preview | Continued gathering feedback. |
| JDK 23 | JEP 480 | Third Preview | Continued gathering feedback. |
| JDK 24 | JEP 499 | Fourth Preview | Version immediately preceding the JDK 25 API. |
| **JDK 25** | **JEP 505** | **Fifth Preview** | open(...) factory and Joiner changed the API structure. |
| JDK 26 | JEP 525 | Sixth Preview | Continued adjusting Joiner names/result types and configuration. |
| JDK 27 | JEP 533 | Seventh Preview | Added exception type parameter to join() and related API changes. |
| JDK 28 | JEP 543 | Final API integrated into Early Access, unchanged signatures from Seventh Preview | Preview marker removed in JDK 28 EA; JDK 28 not yet GA as of 27/11/2026. |

### Current Status as of 27/11/2026

- **JDK 25:** Structured Concurrency remains in its fifth preview. Preview must be enabled at both compile time and runtime.
- **JDK 26:** the feature remains in its sixth preview.
- **JDK 27:** GA release shipped with the seventh preview; `--enable-preview` is still required.
- **JDK 28 Early Access:** JEP 543 has been integrated to finalize the API after seven preview rounds. Early Access documentation no longer marks StructuredTaskScope as preview. JDK 28 is not yet a GA release at the time of this article.

Therefore, **JEP 505 is an important historical/API milestone of Java 25**, while Structured Concurrency remains the ongoing direction. When choosing a JDK for an application, you must use the API matching the running JDK version; do not take Java 25 preview code and assume it is compatible as-is with Java 26/27.

## 5. What Did JEP 505 Change Compared to JDK 24?

The major change of the fifth preview is how scopes are created and how subtask processing policies are chosen.

| Before JDK 25 | JDK 25 API – JEP 505 |
| --- | --- |
| Created scope with a constructor. | Created scope via StructuredTaskScope.open(...). |
| Chose policy via subclasses such as ShutdownOnFailure and ShutdownOnSuccess. | Chose policy via StructuredTaskScope.Joiner. |
| Results and errors were queried through subclass-specific APIs. | join() returns the outcome produced by Joiner or throws FailedException if Joiner reports failure. |
| Timeout was attached to the join operation in the old API. | Timeout is configured on the scope when calling open(...). |
| Configuration was passed via constructor. | Uses a configuration function applied to the default Configuration. |

The purpose of this change is to separate **scope management** from **result aggregation policy**. StructuredTaskScope manages subtask lifecycle and execution; Joiner decides when the scope reaches an outcome and what type join() returns.

### Do Not Use API Patterns from Older Previews

When writing code for JDK 25, do not copy old examples that use constructors or the ShutdownOnFailure/ShutdownOnSuccess subclasses, the throwIfFailed() API, or joinUntil() from older preview designs. Those forms belong to earlier preview versions and are not how JEP 505 is used in JDK 25. Use open(...), Joiner, join(), and scope-level timeout configuration.

## 6. Default Policy of open()

StructuredTaskScope.open() opens a scope with the default policy:

- Waits for all subtasks to complete successfully.
- If one subtask fails, the scope is cancelled and incomplete subtasks are interrupted.
- join() returns null if all succeed.
- If one subtask fails, join() throws StructuredTaskScope.FailedException; the original exception is the cause.

Example:

~~~java
import java.util.concurrent.StructuredTaskScope;

public class CustomerDashboardService {

    record Dashboard(String profile, String orders) {}

    static Dashboard loadDashboard(String customerId)
            throws InterruptedException {

        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(() -> loadProfile(customerId));
            var orders = scope.fork(() -> loadRecentOrders(customerId));

            // Wait for both branches to succeed; failure in one branch cancels the other.
            scope.join();

            return new Dashboard(profile.get(), orders.get());
        } catch (StructuredTaskScope.FailedException e) {
            throw new IllegalStateException(
                    "Unable to load complete dashboard data", e.getCause());
        }
    }

    static String loadProfile(String customerId) throws InterruptedException {
        return "profile:" + customerId;
    }

    static String loadRecentOrders(String customerId) throws InterruptedException {
        return "orders:" + customerId;
    }
}
~~~

The two independent calls run concurrently. The owner thread only combines data after join() completes. If one branch fails, the other branch is requested to stop via interrupt.

FailedException is the scope's exception, while the original exception lies in getCause(). You can classify the cause to map it to an appropriate business error, but you should not lose the root cause when logging or propagating the error to upper layers.

## 7. Joiner: Choosing the Completion Policy for a Subtask Group

StructuredTaskScope.Joiner<T,R> is the component that determines the outcome of join(). JDK 25 provides commonly used Joiners:

| JDK 25 Joiner | When does join() complete? | Result |
| --- | --- | --- |
| allSuccessfulOrThrow() | All succeed; cancels the scope if one branch fails. | Stream<Subtask<T>> in fork order. |
| anySuccessfulResultOrThrow() | When one subtask succeeds; cancels the remaining branches. | Result of the first successful subtask. |
| awaitAllSuccessfulOrThrow() | All succeed; cancels the scope if one branch fails. | null. |
| awaitAll() | All subtasks finish, even if there are errors. | null; does not automatically cancel the scope just because a subtask fails. |

### 7.1. allSuccessfulOrThrow()

Use when all branches must succeed and return the same data type:

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

static List<String> searchAll(List<String> terms)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow())) {

        for (String term : terms) {
            scope.fork(() -> searchIndex(term));
        }

        return scope.join()
                .map(StructuredTaskScope.Subtask::get)
                .toList();
    }
}

static String searchIndex(String term) {
    return "result:" + term;
}
~~~

The result of join() is a stream of successful Subtasks in the order they were forked. Results can be retrieved via Subtask.get() after joining. If one branch fails, Joiner cancels the scope and join() throws FailedException.

### 7.2. anySuccessfulResultOrThrow()

Use when there are multiple fallback sources and only the first successful result is needed:

~~~java
import java.util.concurrent.StructuredTaskScope;

static String fetchFromAnyReplica()
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulResultOrThrow())) {

        scope.fork(() -> fetchPrimary());
        scope.fork(() -> fetchReplicaA());
        scope.fork(() -> fetchReplicaB());

        // Returns the result of the first branch to succeed.
        // Remaining branches are cancelled when no longer needed.
        return scope.join();
    }
}

static String fetchPrimary() { return "primary"; }
static String fetchReplicaA() { return "replica-a"; }
static String fetchReplicaB() { return "replica-b"; }
~~~

If all branches fail, join() throws FailedException. This policy fits independent fallback sources; do not use it when results must be aggregated from all sources.

### 7.3. awaitAllSuccessfulOrThrow()

Use when subtasks return different types and the owner needs to read each handle after joining:

~~~java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow())) {

    var profile = scope.fork(() -> loadProfile(customerId));
    var balance = scope.fork(() -> loadBalance(customerId));
    var permissions = scope.fork(() -> loadPermissions(customerId));

    scope.join();

    return new CustomerView(
            profile.get(),
            balance.get(),
            permissions.get());
}
~~~

The Joiner waits for all branches to succeed and returns null. If any branch fails, the scope is cancelled and join() throws FailedException.

### 7.4. awaitAll()

awaitAll() waits for all subtasks to finish without automatically cancelling the scope when a subtask fails. The Joiner returns null; if you need to inspect individual outcomes, use Subtask.state() and Subtask.exception() after joining.

This policy is suitable when branches have independent side effects and the application wants to collect the status of all branches. Error handling for each branch must be explicit because a single branch failure does not cause join() to fail under this policy.

## 8. Defining a Custom Joiner When Built-in Policies Are Insufficient

Joiner allows implementing custom completion policies. In JDK 25, the primary callbacks include:

- onFork(Subtask) is called when a subtask is forked.
- onComplete(Subtask) is called when a subtask completes successfully or fails.
- result() produces the final result or throws an exception for join().

onFork and onComplete can return true to request scope cancellation. In particular, onComplete can be called concurrently by multiple threads; a Joiner implementation must be thread-safe.

Concise example: collecting successful Subtasks in the callback, then reading results in result() when the joiner is called by the owner:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.StructuredTaskScope;

final class CollectSuccessful<T>
        implements StructuredTaskScope.Joiner<T, List<T>> {

    private final Queue<StructuredTaskScope.Subtask<? extends T>> completed =
            new ConcurrentLinkedQueue<>();

    @Override
    public boolean onComplete(
            StructuredTaskScope.Subtask<? extends T> subtask) {
        if (subtask.state() == StructuredTaskScope.Subtask.State.SUCCESS) {
            completed.add(subtask);
        }
        return false;
    }

    @Override
    public List<T> result() {
        List<T> values = new ArrayList<>();
        for (var subtask : completed) {
            values.add(subtask.get());
        }
        return List.copyOf(values);
    }
}
~~~

Usage:

~~~java
try (var scope = StructuredTaskScope.open(new CollectSuccessful<String>())) {
    scope.fork(() -> queryA());
    scope.fork(() -> queryB());
    scope.fork(() -> queryC());

    return scope.join();
}
~~~

In the example, the onComplete callback only stores handles into a concurrent queue. result() is invoked when the owner performs join and reads results after the subtasks have completed. Do not call Subtask.get() from the onComplete callback running on a child thread; the API specifies that the owner only reads results after joining.

This is an example of the Joiner mechanism, not a place to put all business logic. Joiner should focus on completion policy, result collection, and cancellation decisions; business processing should live in the code calling join().

## 9. Configuring Timeout, Thread Factory, and Scope Name

JDK 25 provides StructuredTaskScope.Configuration. When calling open(Joiner, configFunction), the function receives the default configuration and returns a new configuration. You can configure:

- **ThreadFactory:** creates threads to execute subtasks; defaults to unnamed virtual threads.
- **Timeout:** time limit for the entire scope; the timeout starts when the scope is opened.
- **Name:** scope name for monitoring and management.

Example with a 2-second timeout:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

static List<String> fetchWithTimeout() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
            config -> config.withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(() -> fetchPrimary());
        scope.fork(() -> fetchSecondary());

        return scope.join()
                .map(StructuredTaskScope.Subtask::get)
                .toList();
    } catch (StructuredTaskScope.TimeoutException e) {
        throw new IllegalStateException("Subtasks exceeded deadline", e);
    }
}
~~~

When the timeout expires before or while join() is waiting, the scope is cancelled; incomplete subtasks are interrupted and join() throws StructuredTaskScope.TimeoutException in the JDK 25 API. close() still waits for child threads to finish.

The scope's timeout is a shared deadline for the group of tasks, not a separate timeout for each fork. If individual external services have their own timeouts, configure the timeout on the corresponding HTTP/database client so cancellation can finish quickly.

### Naming Virtual Threads for Observability

~~~java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.StructuredTaskScope;

ThreadFactory factory = Thread.ofVirtual()
        .name("customer-load-", 0)
        .factory();

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow(),
        config -> config.withThreadFactory(factory))) {

    scope.fork(() -> loadProfile(customerId));
    scope.fork(() -> loadOrders(customerId));
    scope.join();
}
~~~

Naming is useful when reading thread dumps or diagnostic logs. There is no need to create a custom thread factory if thread names provide no value to the system; by default the scope already creates virtual threads.

## 10. Cancellation and Interrupt Responsiveness

When Joiner cancels the scope, the JVM sends an interrupt to threads running incomplete subtasks. **An interrupt is a signal requesting a stop**, not a command that forcibly terminates the thread immediately.

Subtasks should:

- Call interrupt-responsive APIs when waiting.
- Not swallow InterruptedException.
- If catching the exception for cleanup, finish cleanup and then rethrow or restore the interrupt status according to the method's contract.
- Close resources in try-with-resources.
- Use client timeouts for I/O that may not respond to interrupts.

Example of a cancellable waiting task:

~~~java
static String slowLookup() throws InterruptedException {
    Thread.sleep(10_000);
    return "completed";
}
~~~

When the thread is interrupted, Thread.sleep throws InterruptedException and the subtask terminates if the exception propagates out.

Example to avoid:

~~~java
static String badLookup() {
    try {
        Thread.sleep(10_000);
    } catch (InterruptedException ignored) {
        // Ignoring interrupt makes it difficult for the scope to finish on time.
    }
    return "completed";
}
~~~

If a subtask ignores interrupts or gets stuck in an uninterruptible API, close() can end up waiting a very long time, or even indefinitely. Structured Concurrency cannot forcibly stop an unresponsive thread.

## 11. Handling Interruption on the Owner Thread

join() can throw InterruptedException if the owner is interrupted while waiting. When that happens, the scope will be closed and subtasks will be cancelled. If caught at an upper layer, the application's interruption policy must be preserved.

Example when throws InterruptedException cannot be declared:

~~~java
static Dashboard loadSafely(String customerId) {
    try {
        return loadDashboard(customerId);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
                "Request interrupted while waiting for subtasks", e);
    }
}
~~~

Do not convert InterruptedException into a normal business error and continue processing as if no cancellation occurred. Interruption typically indicates that the owner or management layer is requesting the work to stop.

## 12. ScopedValue Integration in the Subtask Tree

Java 25 includes **ScopedValue** as a final API. When a scope is opened within a bound ScopedValue scope, threads created to run subtasks inherit the bindings at the time the scope is opened.

Example:

~~~java
import java.util.concurrent.StructuredTaskScope;

final class RequestContextService {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static Dashboard load(String requestId) throws Exception {
        return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var profile = scope.fork(
                        () -> profileRepository.load(REQUEST_ID.get()));
                var orders = scope.fork(
                        () -> orderRepository.load(REQUEST_ID.get()));

                scope.join();
                return new Dashboard(profile.get(), orders.get());
            }
        });
    }
}
~~~

Subtasks can read the same REQUEST_ID without passing parameters through every call layer. The scope captures bindings when opened; bindings at the time of fork must match the bindings captured when opening the scope. This mechanism prevents a child scope from retaining a binding that has already been reverted on the parent thread while a subtask is still running.

Values shared across threads should be immutable objects; if an object is mutable, all accesses must be properly synchronized. ScopedValue does not automatically make a mutable object thread-safe.

## 13. Structured Concurrency and Virtual Threads

Structured Concurrency and virtual threads are two related mechanisms with different goals:

| Mechanism | Role |
| --- | --- |
| **Virtual threads (JEP 444)** | Enables creating many lightweight threads, convenient for blocking I/O tasks. |
| **Structured Concurrency (JEP 505)** | Manages relationships, lifecycle, cancellation, and outcomes of a group of subtasks. |

In JDK 25, StructuredTaskScope defaults to using a thread factory that creates a virtual thread for each subtask. You can replace the factory if you need a different thread creation strategy.

Structured Concurrency does not make a CPU-bound task run faster than the number of physical cores. For heavy computation, concurrency must be bounded appropriately for the CPU and workload. Virtual threads are most useful when many tasks wait on independent I/O; the scope helps manage the lifecycle of that task group.

## 14. How Does Structured Concurrency Differ from ExecutorService and CompletableFuture?

These APIs can coexist in an application, but they express different contracts:

| Criterion | StructuredTaskScope (preview in JDK 25) | ExecutorService | CompletableFuture |
| --- | --- | --- | --- |
| Parent–child lifecycle relationship | Yes, via nested scopes. | Managed manually by the application. | Depends on the created chain of stages. |
| Waiting for task group | join() according to Joiner. | invokeAll, Future.get, or other mechanisms. | allOf, anyOf, and composition. |
| Cancellation on failure | Joiner can cancel remaining subtasks. | Must manage Future/cancel manually. | Cancellation propagation requires explicit design. |
| Observing thread relationships | Scope structure appears in thread dumps. | Usually shows executor/thread pool. | Does not fully represent thread relationships like a scope. |
| JDK 25 API status | Preview, requires enabling preview. | Stable API. | Stable API. |

If a system must run on JDK 25 and cannot accept preview APIs, continue using stable APIs like ExecutorService or CompletableFuture according to current contracts. If the application accepts preview features for evaluation, Structured Concurrency provides a clearer task-group lifecycle model.

## 15. Observing Scope Structure and Thread Dumps

One benefit of Structured Concurrency is that parent–child relationships can be observed via thread dumps. When investigating a slow request, a JSON thread dump can help identify the scope and the threads executing subtasks.

In a test environment, use jcmd to generate a thread dump:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Replace <pid> with the JVM's PID. Inspect the output to observe virtual threads and the structural relationships recorded by the runtime. A thread dump is a point-in-time snapshot; to thoroughly investigate latency, combine it with JFR, logs, and request metrics.

Do not put tokens, customer data, or confidential information in thread or scope names. Scope/thread names may appear in diagnostic tools and logs.

## 16. Compiling and Running Preview Code Properly on JDK 25

Because StructuredTaskScope and related types are preview APIs in Java 25, JDK 25 must be used at both compile time and runtime.

~~~bash
# Verify the right JDK
java --version
javac --version

# Compile code using Java 25 preview API
javac --enable-preview --release 25 StructuredExample.java

# Run with JDK 25 and preview enabled
java --enable-preview StructuredExample
~~~

In Maven/Gradle, compiler and test/runtime JVM configurations must enable preview for release 25. Enabling the flag only in the compiler without enabling it at runtime can still cause errors when running preview class files.

**Preview is tied to the release version.** Class files compiled with the Java 25 preview API are not artifacts that can be carried over as-is to JDK 26 or JDK 27. When upgrading the JDK, you must recompile with the target release's preview API and read the corresponding release documentation. Do not use --release 25 to turn a preview API into a stable API.

### Java 25 API Is Not Identical to JDK 26/27 APIs

| Milestone | Notable Changes After JDK 25 |
| --- | --- |
| **JDK 26 – JEP 525** | allSuccessfulOrThrow() returns a list of results; anySuccessfulResultOrThrow() renamed to anySuccessfulOrThrow(); Joiner adds timeout callback; open configuration switches to UnaryOperator. |
| **JDK 27 – JEP 533** | StructuredTaskScope adds exception type parameter R_X; default join() uses ExecutionException; adds open(UnaryOperator) overload; Joiner and timeout continue to be adjusted. |
| **JDK 28 EA – JEP 543** | Final API integrated, preview marker removed; JDK 28 not yet GA as of 27/11/2026. |

Do not mix JDK 26/27 Joiner names, result types, or exceptions into JDK 25 source code. Use the API docs for the exact release and recompile in CI.

## 17. Limitations and Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| StructuredTaskScope is a preview API | Preview not enabled during compilation. | Use javac --enable-preview --release 25. |
| Runtime rejects preview class file | Preview not enabled or running on a different JDK release than compiled. | Run with JDK 25 using java --enable-preview. |
| Cannot find ShutdownOnFailure | Using pre-JEP 505 API examples. | Switch to StructuredTaskScope.open(...) and Joiner. |
| Cannot find anySuccessfulOrThrow() | Took the API name from JDK 26/27. | In JDK 25, use anySuccessfulResultOrThrow(). |
| Subtask.get() throws state error | Called before join, subtask did not succeed, or scope was cancelled. | Call after join and check policy/outcome. |
| Scope closed but request still waits | Subtask does not respond to interrupt or is blocked in an uninterruptible API. | Use client timeouts, close resources, and design cooperative cancellation. |
| join() throws FailedException | Joiner produced a failure outcome when a subtask failed. | Inspect getCause() and handle the original exception. |
| join() throws TimeoutException | Configured timeout for the scope expired. | Check the deadline, individual dependency durations, and cancellation. |
| fork() or join() reports wrong owner thread | A thread other than the owner is calling scope management operations. | Only the owner may fork, join, and close. |
| Cannot fork after join | Scope has transitioned to the waiting/result phase. | Finish all fork calls before calling join. |
| Scope close waits indefinitely | Subtask ignores interrupt or I/O has no timeout. | Make subtask responsive to interrupts and set I/O timeouts. |
| ScopedValue not inherited as expected | Scope opened outside the expected binding or binding changed between open and fork. | Bind context before open; keep bindings consistent throughout the scope lifecycle. |

### Pre-Application Checklist

1. Verify JDK release and preview status.
2. Confirm subtasks are genuinely independent and can run concurrently.
3. Choose a Joiner matching the result policy.
4. Set timeouts for the scope and for each I/O dependency if needed.
5. Ensure subtasks respond to interruption.
6. Only the owner thread calls fork/join/close.
7. Read subtask results after join.
8. Use immutable context data when sharing via ScopedValue.
9. Evaluate potential API changes before putting preview features on critical paths.

## 18. Hands-on Exercises

### Exercise A — Run Two Subtasks with Different Result Types

Write a service that fetches profile and orders concurrently using StructuredTaskScope.open(). Call join() and then combine the two results.

**Pass criteria:** understand the open/fork/join/get/close order and handle FailedException.

### Exercise B — Compare Two Joiner Policies

Run three tasks of the same data type with allSuccessfulOrThrow(); then replace it with anySuccessfulResultOrThrow(). Make one task finish quickly and two tasks slow.

**Pass criteria:** explain when the scope waits for all and when it cancels the remaining branches.

### Exercise C — Verify Cancellation

Create one subtask that throws an exception and one subtask currently in Thread.sleep. Observe the remaining branch receiving an interrupt and the scope closing after the thread finishes.

**Pass criteria:** explain why interruption is a cooperative signal and why a task not responding to interrupts can make close wait a long time.

### Exercise D — Configure Timeout

Open a scope with a 1-second timeout. One subtask takes 200 ms, another takes 5 seconds. Record the exception and scope close duration.

**Pass criteria:** distinguish scope timeout from HTTP/database client timeouts.

### Exercise E — Propagate Request Context

Bind a request ID with ScopedValue before opening the scope. Fork two subtasks that read the request ID in the service/repository.

**Pass criteria:** explain that bindings are captured when opening the scope and why shared objects must be immutable or synchronized.

### Exercise F — Observe Thread Dumps

Name virtual threads using a ThreadFactory, run subtasks long enough, then generate a JSON thread dump with jcmd.

**Pass criteria:** identify the owner, subtasks, and scope relationship in the observed output.

### Exercise G — Compare APIs Across Releases

Compile the JDK 25 example with --enable-preview --release 25. Read the JDK 26, 27, and JDK 28 Early Access API docs to list changes to Joiner, exceptions, and preview status.

**Pass criteria:** do not treat JDK 25 preview source code as a stable API or compatible as-is with newer releases.

## 19. Self-Check Questions

1. How does Structured Concurrency organize the relationship between a task and its subtasks?
2. Why is StructuredTaskScope used in try-with-resources?
3. Which thread is the owner and which operations may only the owner invoke?
4. How does fork() differ from calling a method sequentially?
5. How does the default join() behave when a subtask fails?
6. What does Joiner decide and what built-in policies exist in JDK 25?
7. In what scenarios is anySuccessfulResultOrThrow() appropriate?
8. Why may Subtask.get() only be called after join succeeds?
9. How does a scope timeout differ from an HTTP client timeout?
10. Why can close() still wait a long time after the scope has been cancelled?
11. Under what conditions is ScopedValue inherited into subtasks?
12. Why does Java 25 preview code require enabling preview at both compiler and runtime?
13. What did JEP 505 change compared to the fourth preview API?
14. What is the status of Structured Concurrency in JDK 27 and JDK 28 Early Access as of 27/11/2026?

## 20. Official References

- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): goals and API changes in JDK 25.
- [StructuredTaskScope — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): open, fork, join, timeout, cancellation, and ScopedValue inheritance.
- [StructuredTaskScope.Joiner — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): built-in completion policies and custom Joiners.
- [Structured Concurrency — Java 25 Core Libraries Guide](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): concepts, scope workflow, Joiner, and configuration.
- [Preview Features — Java SE 25](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): how to compile/run preview features and compatibility limits across releases.
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): changes in JDK 26.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): changes in JDK 27.
- [JDK 27 StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): JDK 27 preview API and R_X exception type.
- [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543): finalizing the API after seven preview rounds in JDK 28.
- [JDK 28 Early Access StructuredTaskScope API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): final API documentation in JDK 28 EA, not yet a GA release.
- [OpenJDK review — Implement JEP 543](https://www.mail-archive.com/core-libs-dev%40openjdk.org/msg75715.html): integration changes to remove preview markers and update @since for JDK 28.

**Currency note:** Structured Concurrency is Java's current API direction and has been finalized in JDK 28 Early Access source code under JEP 543. However, JDK 25 still only provides the fifth preview (JEP 505); JDK 27 GA remains the seventh preview. Use code and compiler/runtime flags matching the JDK version; do not take APIs from older preview rounds or mix JDK 26/27 signatures into JDK 25 source code.

**Deliverable:** a Java 25 program using StructuredTaskScope.open(), multiple subtasks, an appropriate Joiner, error/cancellation handling, timeout configuration, execution output with preview flags, and a comparison table of JDK 25/26/27/28 status. The deliverable must demonstrate your understanding of the fifth preview's scope and your ability to assess API stability before adopting it in an application.
