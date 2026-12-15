# Managing the Lifetime of Related Task Groups

An aggregation request often needs to call multiple independent services: fetching a customer profile, an order list, and access permissions. These calls can run concurrently to reduce wait time. However, when one call fails, the request times out, or the user cancels the request, the application must know where the remaining tasks are running, how to stop them, and how to wait for them to finish before returning control to the caller.

If you spawn threads or submit tasks to an executor and only keep separate Future handles, the parent-child relationship among tasks is easily lost. A method can return while a child task continues running in the background; an exception may surface only when a Future is read; cancelling one Future does not automatically ensure other tasks are cancelled. Structured Concurrency solves this problem by treating a group of related tasks as a single unit of work with an explicit scope and lifetime.

In Java 26, the StructuredTaskScope API is in its sixth preview under JEP 525. This lesson uses the JDK 26 API for hands-on practice. As of 27-11-2026, JDK 27 continues the seventh preview under JEP 533; JEP 543 has been integrated into the JDK 28 development branch to finalize the API. JDK 28 is not yet a GA release at this point, so it is important to distinguish preview APIs in released JDKs from the final status being prepared for JDK 28.

## 1. Identifying the Task Lifetime Problem

Suppose an API needs to return a customer Dashboard. To build the result, it calls three independent services:

- fetchProfile: fetches the customer profile.
- fetchOrders: fetches the list of orders.
- fetchPermissions: fetches access permissions.

These tasks can start at the same time. The request should return only once all required data is gathered. If one task fails, the request cannot build a complete Dashboard; the other two tasks should be asked to stop early to save resources.

With a disconnected task-creation model, the following questions must be handled manually:

1. Who owns the tasks and is responsible for waiting for them to complete?
2. If the parent task is cancelled, are the child tasks requested to stop?
3. If one task fails, do the remaining tasks keep running?
4. When the parent task returns, are any child tasks still running?
5. When are child task exceptions propagated back to the parent task?
6. Can the group of tasks be observed as a single unit in a thread dump?

A structured task group puts all these answers inside a single scope. The parent task opens a scope, forks the child tasks, joins to collect results or errors, and then closes the scope. Child tasks cannot live beyond the lifetime of the scope that contains them.

## 2. Components of StructuredTaskScope

StructuredTaskScope in JDK 26 belongs to the java.util.concurrent package. The core model includes:

| Component | Role |
|---|---|
| open() | Opens a scope and establishes the current thread as its owner |
| fork(Callable/Runnable) | Starts a subtask within the scope |
| Subtask | Handle representing the result and state of a subtask |
| join() | Waits for subtasks according to the Joiner policy and returns a result or throws an error |
| Joiner | Determines how to handle subtask completion, failure, or cancellation conditions |
| close() | Cancels unfinished subtasks if needed, then waits for all child threads to terminate |

By default, fork creates one virtual thread per subtask. You can configure a different ThreadFactory when you need custom thread naming or a different thread creation mechanism. By default, a scope sets no timeout and no name for monitoring.

Scopes are designed to be used with try-with-resources:

~~~java
try (var scope = StructuredTaskScope.open()) {
    // fork subtasks
    scope.join();
    // process results after join
}
~~~

The owner is the thread that called open(). Only the owner may call fork, join, and close. Do not pass the scope to a child thread so the child can fork additional tasks into the same scope. If a child task needs to create its own task group, it opens a nested scope and owns that scope itself.

All calls to fork must happen before join. Within a scope, join is called once to obtain an outcome; after join, no more subtasks may be forked. These rules bound task lifetimes and make control flow easy to reason about.

## 3. Lifecycle from open to close

A scope passes through the following phases:

~~~text
Owner thread
    |
    v
open() --------------> Create scope, owner is established
    |
    v
fork(task A) --------> Virtual thread A starts
fork(task B) --------> Virtual thread B starts
fork(task C) --------> Virtual thread C starts
    |
    v
join() --------------> Wait according to Joiner policy
    |
    +---- success ----> Receive result or read Subtask.get()
    |
    +---- failure ----> Joiner may cancel remaining tasks
    |
    +---- timeout ----> Cancel unfinished tasks if timeout is configured
    |
    v
close() -------------> Wait for every thread in scope to terminate
    |
    v
Owner continues outside scope
~~~

Key principles:

- The owner does not proceed past close while any thread running a subtask has not finished.
- close cancels the scope if it has not been cancelled already; unfinished subtasks receive an interrupt.
- close always waits for child threads to terminate, even when the scope has already been cancelled.
- If the owner forks tasks and leaves the scope without attempting to call join, close still cancels and waits for tasks to terminate, and then reports a scope usage error.
- If join is interrupted by InterruptedException, the scope is closed and unfinished tasks are requested to stop.

Structured concurrency does not kill threads immediately. Cancelling a scope is a cancellation signal, typically delivered via interrupt. Child tasks must cooperate by using interruptible APIs, checking interrupt status, or exiting early upon receiving a cancellation request.

## 4. Practice: Aggregating Multiple Tasks into One Result

The following example calls two independent services: fetching a profile and fetching orders. Both must succeed before building the Dashboard.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

record UserProfile(String id, String name) { }
record Order(String id, long amount) { }
record Dashboard(UserProfile profile, List<Order> orders) { }

final class DashboardService {

    Dashboard load(String customerId) throws InterruptedException {
        try (var scope = StructuredTaskScope.open()) {
            var profileTask = scope.fork(
                () -> fetchProfile(customerId)
            );

            var ordersTask = scope.fork(
                () -> fetchOrders(customerId)
            );

            // Wait for both to succeed; if one task fails, cancel the other.
            scope.join();

            // Read results only after join succeeds.
            return new Dashboard(
                profileTask.get(),
                ordersTask.get()
            );

        } catch (StructuredTaskScope.FailedException e) {
            Throwable cause = e.getCause();

            if (cause instanceof IOException io) {
                throw new UncheckedIOException(io);
            }

            throw new IllegalStateException(
                "Cannot build Dashboard",
                cause
            );
        }
    }

    private UserProfile fetchProfile(String customerId)
            throws IOException, InterruptedException {
        // Call profile service.
        throw new UnsupportedOperationException("Illustrative example");
    }

    private List<Order> fetchOrders(String customerId)
            throws IOException, InterruptedException {
        // Call order service.
        throw new UnsupportedOperationException("Illustrative example");
    }
}
~~~

In this example:

1. The owner opens a scope.
2. Two independent calls are forked, each running in a virtual thread.
3. join waits for both to succeed or stops early when one task fails.
4. If join succeeds, get() retrieves each subtask's result.
5. If a subtask fails, join throws FailedException with the failed subtask's exception as its cause; the remaining subtasks are asked to stop.
6. try-with-resources closes the scope and waits for child threads to finish before the method exits.

Subtask.get() should be called only after join has completed successfully. Calling it before a subtask finishes, or when the subtask is not in state SUCCESS, throws an invalid-state error.

## 5. Choosing a Joiner Policy for Your Goal

The Joiner determines when the scope considers its work ready to conclude and what data join() returns. Do not pick a policy out of habit; choose based on the business semantics of the task group.

| Joiner in JDK 26 | Behavior | Use Case |
|---|---|---|
| awaitAllSuccessfulOrThrow() | Waits for all to succeed; if one fails, cancels remaining tasks and throws | Tasks return different types, and all are required |
| allSuccessfulOrThrow() | Returns a List of results in fork order if all succeed; cancels and throws if a task fails | Multiple tasks of the same result type, all required |
| anySuccessfulOrThrow() | Returns the result of the first task to succeed; cancels unfinished tasks; throws if all fail | Querying multiple replicas or fallback sources where one result suffices |
| awaitAll() | Waits for all tasks to finish without cancelling the scope solely because one fails; join returns null | Tasks perform side effects or require inspecting every state afterward |
| allUntil(predicate) | Collects subtask states and cancels the scope when the predicate returns true | Custom cancellation policies, such as enough results or exceeding a failure threshold |

If you implement a custom Joiner or use an allUntil predicate, you must make the callback safe when multiple subtasks complete concurrently. onComplete may be called from multiple threads; do not share mutable counters or collections across callbacks without proper synchronization. Create a fresh Joiner per scope and keep main business logic in the code handling results after join.

### 5.1. Waiting for Every Task to Succeed

This is the default policy of StructuredTaskScope.open() in JDK 26. You can specify Joiner.awaitAllSuccessfulOrThrow() explicitly to make intent clear:

~~~java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow())) {

    var user = scope.fork(() -> fetchUser());
    var settings = scope.fork(() -> fetchSettings());

    scope.join();

    return new AccountView(user.get(), settings.get());
}
~~~

This policy fits when results have different types and all are mandatory. If any task fails, the scope is cancelled and join throws FailedException.

### 5.2. Needing Only One Task to Succeed

For example, a service with two independent replicas. The application needs only the first successful response:

~~~java
import java.util.concurrent.StructuredTaskScope;

String lookup(String key) throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {

        scope.fork(() -> lookupPrimary(key));
        scope.fork(() -> lookupReplica(key));

        return scope.join();
    }
}
~~~

When one subtask succeeds, the Joiner returns that result and asks the remaining tasks to stop. If every task fails, join throws FailedException.

The result comes from the first task to complete successfully, not necessarily the task forked first. If two sources have inconsistent data or differing reliability levels, do not apply this policy mechanically; consider validating result quality inside the subtask itself or designing an appropriate policy.

### 5.3. Collecting Results of All Tasks of the Same Type

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

List<String> searchAll(List<String> endpoints)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow())) {

        for (String endpoint : endpoints) {
            scope.fork(() -> search(endpoint));
        }

        return scope.join();
    }
}
~~~

allSuccessfulOrThrow() returns a List of results in fork order, not completion order. If one task fails, the remaining tasks are cancelled and join throws FailedException.

Do not fork an unbounded number of tasks simply because virtual threads are used by default. With very large input lists, batch the work, limit concurrency, or apply backpressure to protect downstream services and system resources.

### 5.4. Waiting for All Even on Failure

awaitAll() does not cancel the scope when a subtask fails. After join, the owner can inspect each subtask's state to summarize successes and failures.

This policy fits when each task performs an independent side effect, or when the application needs to collect all error results for reporting. Do not call get() on a subtask that has not succeeded; check its state first.

## 6. Timeouts and Time Bounds for a Task Group

You can set a timeout when opening a scope via configuration:

~~~java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

String lookupWithTimeout(String key) throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow(),
            config -> config.withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(() -> lookupPrimary(key));
        scope.fork(() -> lookupReplica(key));

        return scope.join();
    }
}
~~~

The timeout starts when the scope is opened, not only when join is called. If the timeout expires before or while join is waiting, the scope is cancelled and the Joiner is notified via onTimeout(). With default Joiners, join throws StructuredTaskScope.TimeoutException.

A scope timeout bounds the entire group of tasks. It does not replace timeouts on individual I/O operations. For instance, HTTP clients, database drivers, or sockets should still have their own timeouts so subtasks can release resources and respond to cancellation on time.

Nor is a timeout a mechanism to kill threads. If a child task calls an API that ignores interrupts or blocks in an un-cancellable operation, close may have to wait a very long time. Thus, timeout design must go hand in hand with I/O APIs that support timeouts and proper interrupt-handling code.

## 7. Error Handling and Interrupts

There are three scenarios to distinguish:

| Scenario | Manifestation in JDK 26 | How to Handle |
|---|---|---|
| A subtask fails | join throws StructuredTaskScope.FailedException; cause is the error from the subtask | Handle based on cause type, log at an appropriate boundary, and let the scope stop remaining tasks |
| Owner is interrupted during join | join throws InterruptedException | Let the exception propagate if the signature permits; if caught without rethrowing, restore interrupt status with Thread.currentThread().interrupt() |
| Scope timeout expires | join throws StructuredTaskScope.TimeoutException if the Joiner produces no alternative result | Return timeout or fallback per service policy; scope still waits for child tasks to finish on close |

Do not swallow InterruptedException:

~~~java
try {
    performBlockingWork();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

If a method can declare throws InterruptedException, it is usually best to let the exception propagate. If you must catch it to convert into a business error, preserve the interrupt status or ensure the caller receives an equivalent cancellation signal.

Child tasks should use interruptible APIs. If there is a long computation loop, periodically check Thread.currentThread().isInterrupted() and exit early. Never catch InterruptedException and then keep working as if no cancellation request had occurred.

## 8. Nested Scopes: Task Groups Can Have Hierarchical Structure

A subtask can open its own scope to fork smaller subtasks. In that case, lifetimes form a tree:

~~~text
Request
  |
  +-- Scope: Dashboard
        |
        +-- Subtask: Load profile
        |
        +-- Subtask: Load orders
        |      |
        |      +-- Scope: Order details
        |              |
        |              +-- Subtask: Load items
        |              +-- Subtask: Load shipment
        |
        +-- Subtask: Load permissions
~~~

When the Load orders task finishes, its child scope must close before that subtask completes. The parent scope can finish only after its direct child tasks finish. This keeps nested task lifetimes aligned with business dependencies.

Do not open a nested scope from a thread that does not own the parent scope and then try to manipulate the parent scope from that thread. Each scope has its own owner, and fork, join, and close operations may only be performed by the respective scope's owner.

StructuredTaskScope also inherits ScopedValue bindings at the moment the scope is opened. This is useful for passing immutable context such as request ID, user ID, or trace context down to subtasks without adding parameters to every call. If a shared value can be mutable, proper synchronization or immutable data must still be ensured.

## 9. Why Must close Wait for Child Tasks to Finish?

A critical guarantee of structured concurrency is that the parent task does not continue past the scope boundary while child tasks are still running. close cancels unfinished tasks and then waits for those threads to terminate.

This prevents situations such as:

- A method returning a response while a child task is still using expired request data.
- Resources or transactions being closed while a child task is still using them.
- Child task exceptions occurring after the caller has received a result and no one is observing anymore.
- Child tasks continuing to hold sockets, file handles, or connection pools after a request is cancelled.

However, close does not guarantee a bounded wait time. If a child task ignores interrupts, gets stuck in a native call, or waits on an I/O operation without a timeout, the parent scope must wait too. That is why cancellation cooperation is a mandatory part of task design.

A child task should:
- Use APIs that are interruptible or have timeouts.
- Close resources in try-with-resources.
- Avoid holding locks for a long time while waiting on I/O.
- Not swallow interrupt signals.
- Not spawn detached threads to continue work after the subtask finishes.

## 10. Observing and Diagnosing Task Lifetimes

Structured concurrency makes parent-child relationships explicit in source code and improves observability. When investigating slow or non-terminating tasks, inspect thread dumps to determine:

- Whether the owner thread is waiting in join or processing results.
- Which subtasks are still running and which APIs they are waiting on.
- Whether any task has been interrupted but has not yet exited.
- Which nested scopes are holding child threads.
- Whether any task is holding a lock or waiting on an external resource.

In JDK 26, a scope can be configured with a name for monitoring and management. A ThreadFactory can also be configured to name virtual threads. Thread and scope names should tie clearly enough to the request or business operation for tracing, without including sensitive data.

Do not use the number of running threads as the sole health metric. Also track join duration, cancellation counts, task failure rates, time from interrupt to task termination, and timeout rates by dependency type.

## 11. API Status Across Java Versions

StructuredTaskScope has gone through multiple rounds of changes. When upgrading, it is essential to use the exact API of the target JDK rather than copying code from an older preview.

| Version | Status | Practical Implication |
|---|---|---|
| JDK 19–20 | Incubator (JEP 428, JEP 437) | Early experimental APIs |
| JDK 21–24 | Preview across several JEPs | API evolved between preview rounds |
| JDK 25 | Fifth Preview (JEP 505) | Moved to the open/fork/join/Joiner design |
| JDK 26 | Sixth Preview (JEP 525) | The API used in this lesson's examples; still requires enabling preview |
| JDK 27 | Seventh Preview (JEP 533) | Changes join exception types and some APIs; do not use JDK 26 preview class files |
| JDK 28 development | JEP 543 finalises Structured Concurrency | API integrated to become an official feature; JDK 28 is not GA as of 27-11-2026 |

In older preview rounds there were examples using ShutdownOnFailure or ShutdownOnSuccess classes. Those classes belonged to the preview design before the API was restructured. When writing code for JDK 26, use StructuredTaskScope.open() and Joiner instead of those old examples.

JDK 26 requires enabling preview. JDK 27 is still preview, but the API changed: StructuredTaskScope adds the exception type parameter R_X and join defaults to ExecutionException instead of FailedException. JDK 28 integrates JEP 543 to finalize the API after JDK 27; when moving to JDK 28, recompile against the final API and drop the preview flag when using a released JDK 28 build.

## 12. Compiling and Running on JDK 26

For code using StructuredTaskScope in JDK 26, preview must be enabled on both the compiler and the JVM:

~~~sh
javac --enable-preview --release 26 -d out DashboardService.java Main.java
java --enable-preview -cp out Main
~~~

The java command illustrates a project entry point Main that invokes DashboardService; DashboardService in the example is a service component, not a standalone executable class. Do not run class files compiled with JDK 26 preview on JDK 27 or JDK 28. Recompile with the target JDK and verify exception types and Joiner methods.

For JDK 26, key points to remember:
- StructuredTaskScope, Joiner, Subtask, and related types are preview APIs.
- Joiner.anySuccessfulOrThrow() returns the first successful result.
- Joiner.allSuccessfulOrThrow() returns a List of results in fork order.
- Joiner.awaitAllSuccessfulOrThrow() fits when subtasks return different types.
- FailedException carries the failed subtask's cause.
- TimeoutException is thrown when a timeout expires and the Joiner produces no alternative result.

## 13. Stable Alternative When Preview Cannot Be Used

If an application must run on JDK 26 or JDK 27 and cannot accept preview APIs, you can still use ExecutorService with virtual threads, which have been final since Java 21:

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

Dashboard load(String customerId) throws InterruptedException {
    try (ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor()) {

        Future<UserProfile> profile =
            executor.submit(() -> fetchProfile(customerId));

        Future<List<Order>> orders =
            executor.submit(() -> fetchOrders(customerId));

        try {
            return new Dashboard(profile.get(), orders.get());
        } catch (InterruptedException e) {
            profile.cancel(true);
            orders.cancel(true);
            throw e;
        } catch (ExecutionException e) {
            profile.cancel(true);
            orders.cancel(true);
            throw new IllegalStateException(
                "Cannot build Dashboard",
                e.getCause()
            );
        }
    }
}
~~~

ExecutorService is a stable API. This example uses Future to retrieve results and cancels tasks when a failure occurs. try-with-resources closes the executor and waits for tasks to finish. However, the caller must manage task relationships, error policies, cancellation, and completion waiting manually; StructuredTaskScope packages those rules into a scope and Joiner.

If a task group needs rich cancellation policies or has clear parent-child relationships, StructuredTaskScope expresses intent more directly. If submitting a few independent tasks to an executor and managing Futures manually suffices, ExecutorService remains a valid option, not an obsolete API.

## 14. Common Design Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Child task still running after parent method returns | Spawned disconnected tasks without waiting or properly closing the executor | Place the task group inside a scope or manage an executor with explicit lifetime |
| Calling get() before join() | Subtask is not guaranteed to be complete | Call join first, then get results only when state is successful |
| Forking after join() | Scope has already transitioned to the outcome phase | Complete all forking before join |
| Calling fork/join/close from another thread | Violates scope ownership | Only the owner thread operates on the scope |
| One task fails but others keep running | Chose a Joiner that does not cancel on error or used awaitAll policy | Choose a policy suited to business requirements |
| Task is interrupted but does not stop | Task swallows InterruptedException or uses a non-interruptible API | Design tasks to cooperate with cancellation and set I/O timeouts |
| close() waits too long | Subtask does not terminate after cancellation | Inspect thread dumps, blocking calls, locks, and I/O timeouts |
| All tasks cancelled even though one result is enough | Chose a wait-all policy | Use anySuccessfulOrThrow if only the first successful result is needed |
| Using FailedException on JDK 27/28 | Copied JDK 26 preview code onto a changed API | Use the exception types of the exact target JDK and recompile |
| JDK 26 code fails to run due to preview disabled | Missing preview flag at compile or run time | Pass --enable-preview to both javac and java on JDK 26 |

## 15. Task Group Design Checklist

- [ ] Determine whether tasks are truly independent and can execute concurrently.
- [ ] Identify which tasks are mandatory and which can use the first successful result.
- [ ] A clear owner opens, forks, joins, and closes each scope.
- [ ] Fork all tasks before calling join.
- [ ] Choose a Joiner aligned with the business goal.
- [ ] Call Subtask.get() only after join and when the subtask succeeded.
- [ ] Handle subtask failures, owner interrupts, and timeouts separately.
- [ ] Subtasks respond to interrupts and have timeouts on I/O operations.
- [ ] close is allowed to wait for child tasks to finish; do not assume cancellation is an instant kill.
- [ ] Nested scopes are closed in the proper order.
- [ ] Do not fork unboundedly merely because each subtask uses a virtual thread.
- [ ] Verify the exact JDK version, preview/final status, and API exception types.
- [ ] If preview cannot be accepted in JDK 26/27, use ExecutorService and manage Futures explicitly.
- [ ] When using released JDK 28, compile against the final API and drop the preview flag.

## References

- [Java SE 26 StructuredTaskScope API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): open, fork, join, close, owner, cancellation, and timeout configuration.
- [Java SE 26 StructuredTaskScope.Joiner API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): policies awaitAllSuccessfulOrThrow, allSuccessfulOrThrow, anySuccessfulOrThrow, awaitAll, and allUntil.
- [Java SE 26 Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html): usage workflow, results, Joiners, and exception handling.
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): status of Structured Concurrency in JDK 26.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): changes in JDK 27.
- [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543): finalizing the feature in the JDK 28 development branch.
- [Java SE 27 StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): preview API and exception types in JDK 27.
- [OpenJDK review: Implement JEP 543](https://www.mail-archive.com/core-libs-dev@openjdk.org/msg75715.html): changes to promote Structured Concurrency to an official API in JDK 28.
- [Java SE 26 ExecutorService API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): stable option for managing executors and task lifetimes.
