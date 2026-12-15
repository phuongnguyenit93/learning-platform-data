# The Problem of Subtasks Outliving Their Parent Task

> Updated 29-11-2026. Structured Concurrency is finalized under JEP 543 in JDK 28. JDK 28 is currently in Early Access; the API is stable in this release. On JDK 27, `StructuredTaskScope` is still in its seventh preview and requires enabling preview for both compilation and execution.

A parent task often splits into multiple subtasks to call services, query data, or process independent parts concurrently. If the parent task finishes while a subtask is still running, that task can become an *orphan task*: it continues consuming resources even though its result is no longer needed by the caller.

This situation typically occurs when a program spawns threads, submits tasks to an executor, or creates a `CompletableFuture` and then returns without waiting for, cancelling, or transferring task ownership to another component. Structured Concurrency addresses the case where subtasks truly belong to the same request: their lifetimes are bounded within a scope, and the parent task cannot leave the scope while child threads are still running.

## 1. Why Can a Subtask Outlive Its Parent Task?

Consider a handler that needs to return a user profile. During processing, it submits an additional cache update task to a shared executor:

```java
import java.util.concurrent.ExecutorService;

class ProfileService {
    private final ExecutorService executor;

    ProfileService(ExecutorService executor) {
        this.executor = executor;
    }

    Profile loadProfile(String userId) {
        executor.submit(() -> refreshCache(userId));
        return readProfile(userId);
    }

    private void refreshCache(String userId) {
        // May take a long time to read and write the cache
    }

    private Profile readProfile(String userId) {
        return new Profile(userId);
    }
}

record Profile(String userId) {}
```

`loadProfile` can return immediately after `readProfile`, while `refreshCache` is still running. The executor is managed outside `ProfileService`, so the parent method returning does not cause the executor to automatically cancel the submitted task. This can be intentional behavior if refreshing the cache is an independent background job. However, if `refreshCache` is part of the current request, its lifetime is detached from the request's lifetime.

Another common variant is creating a thread directly:

```java
record Request(String id) {}

class UnstructuredHandler {
    void handleRequest(Request request) {
        Thread.ofVirtual().start(() -> writeAuditRecord(request));
        sendResponse(request);
    }

    private void writeAuditRecord(Request request) {
        // Audit writing may continue after handleRequest returns
    }

    private void sendResponse(Request request) {
        // Send response to caller
    }
}
```

Virtual threads are lighter than platform threads, but that does not automatically bind the thread's lifetime to `handleRequest`. The method can return a response while `writeAuditRecord` continues to run.

## 2. Consequences of Orphan Tasks

When a subtask persists after its parent task finishes, the program may encounter the following issues:

- **Resource waste:** the task keeps holding threads, sockets, connections, buffers, or memory after its result is no longer used.
- **Writing data at the wrong time:** a background task may update caches or write data after the request has failed, been cancelled, or already returned a different result.
- **Hard-to-observe errors:** if a `Future` is discarded, the task's exception may go unread; logs and traces are also difficult to correlate back to the original request.
- **Missing context:** the task may run after the parent task's request context, security context, or scoped values have gone out of scope.
- **Difficult coordinated cancellation:** the caller must manually hold handles to every `Future`, track their status, and decide when to call `cancel(true)`.

The core issue is unclear task ownership. If a task is part of a parent task, the parent task must take responsibility for waiting for the result or cancelling the task before finishing. If a task is an independent background job, ownership must be handed over to a longer-lived component, such as a service managing an executor or a job queue.

## 3. Bounding Lifetimes with Structured Concurrency

Structured Concurrency organizes subtasks inside a `StructuredTaskScope`. The thread that opens the scope is the *owner*. The owner calls `fork(...)` to create subtasks, calls `join()` to receive the group's outcome, and then closes the scope. The common idiom is to place the scope inside `try-with-resources`:

```text
request handler (owner)
    |
    +-- open StructuredTaskScope
    |       |
    |       +-- fork: fetch user
    |       |
    |       +-- fork: fetch orders
    |       |
    |       +-- join: wait for results / handle errors
    |       |
    |       +-- close: ensure child threads have terminated
    |
    +-- return result to caller
```

The crucial point is that `close()` prevents the owner thread from proceeding past the scope while threads executing subtasks are still running. If the scope does not yet have a completed outcome, `close()` cancels the scope, interrupts unfinished tasks, and waits for all those threads to finish. As a result, subtasks cannot continue existing beyond the scope's lifetime boundary.

## 4. Example: Two Subtasks Belonging to the Same Request

Suppose a dashboard page needs user information and an order list. Two independent calls can run concurrently, yet both are components of a single page load:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String id, String name) {}
record Order(String id) {}
record Dashboard(User user, List<Order> orders) {}

class DashboardService {
    Dashboard load(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> fetchUser(userId));
            var orders = scope.fork(() -> fetchOrders(userId));

            // Wait for both tasks to succeed or handle a failure in one task
            scope.join();

            return new Dashboard(user.get(), orders.get());
        }
    }

    private User fetchUser(String userId) {
        return new User(userId, "Duke");
    }

    private List<Order> fetchOrders(String userId) {
        return List.of(new Order("order-101"), new Order("order-102"));
    }
}
```

On JDK 28, `StructuredTaskScope.open()` uses the default policy: `join()` waits for all tasks to succeed or for one task to fail. If all succeed, the owner reads results using `Subtask.get()` and constructs `Dashboard`. If one task fails, the scope cancels the remaining tasks and `join()` throws `ExecutionException` with the failed task's error as the `cause`.

`try-with-resources` calls `close()` along every exit path from the block, even when `join()` throws an exception. The owner only proceeds beyond the scope after the child threads have terminated. Thus `load(...)` cannot return a `Dashboard` while the two subtasks of the page load are still silently running in the background.

## 5. What Happens When the Parent Task Exits Early?

Not every execution path reaches `join()` normally. The owner might be interrupted, a computation inside the `try` block might throw an exception, or the program might exit the block before tasks complete. `try-with-resources` still invokes `close()`.

`close()` handles this situation in the following steps:

1. If `join()` has not completed with an outcome, the scope is cancelled.
2. Threads running incomplete subtasks receive an interrupt signal.
3. The owner waits until all threads executing subtasks finish.
4. Only then does the owner finish closing the scope and proceed outside the resource block.

There is an important usage rule to remember: after calling `fork()` for tasks, the owner must attempt to call `join()` to obtain an outcome. If the scope is closed after forking without ever attempting `join()`, `close()` still closes the scope and waits for the child threads, and then throws `IllegalStateException` to signal a structural usage error.

If the owner is interrupted during `join()`, `join()` throws `InterruptedException`. When `try-with-resources` closes the scope, `close()` cancels and waits for the subtasks. If the owner itself is interrupted while `close()` is waiting, `close()` continues waiting until the child threads terminate and then restores the owner's interrupted status.

## 6. Task Cancellation Is Cooperative

Structured Concurrency does not forcibly kill a thread. When a scope is cancelled, threads running unfinished tasks receive an interrupt signal. Subtasks must respond to that signal by exiting loops, stopping interruptible I/O, or releasing resources.

Example of a task with a loop that checks the interrupt status:

```java
class InterruptibleWorker {
    static void performWork() throws InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }

        throw new InterruptedException("Task cancelled");
    }

    private static void doOneUnitOfWork() {
        // Perform one finite unit of work
    }
}
```

If an API throws `InterruptedException`, let the exception propagate when the signature permits, or restore the interrupt flag before finishing:

```java
try {
    blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

A task that ignores interrupts or gets stuck in an uninterruptible operation can cause `close()` to wait indefinitely. Therefore, every task placed inside a scope needs a way to terminate when cancelled; for I/O, configure timeouts and use APIs capable of responding to interruption.

## 7. Wait for All or Stop Once Enough Results Are Ready?

The default policy fits when the parent task needs every result. There are cases where the owner only needs the first successful result, such as calling two redundant replicas. In that case, you can use `Joiner.anySuccessfulOrThrow()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

class ReplicaClient {
    String fetchFromAnyReplica() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(() -> fetchFromPrimary());
            scope.fork(() -> fetchFromReplica());

            return scope.join();
        }
    }

    private String fetchFromPrimary() {
        return "primary result";
    }

    private String fetchFromReplica() {
        return "replica result";
    }
}
```

When one task succeeds, the Joiner cancels the remaining tasks because the owner already has the required result. If all tasks fail, `join()` throws `ExecutionException`. `close()` still waits for the interrupted threads to finish before the method returns.

A timeout can be set when the parent task has an explicit time budget:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

class TimedRemoteCall {
    static void callWithTimeout() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                config -> config.withTimeout(Duration.ofSeconds(2)))) {
            scope.fork(() -> callRemoteService());
            scope.join();
        }
    }

    private static String callRemoteService() {
        return "response";
    }
}
```

The timeout starts from when the scope is opened. When it expires before or while `join()` is waiting, the scope is cancelled and incomplete tasks are interrupted. With the default Joiner policy, `join()` throws `ExecutionException` with `StructuredTaskScope.CancelledByTimeoutException` as its cause. A timeout only signals cancellation; it does not guarantee that an uncooperative task will stop immediately.

## 8. Keeping Context and Resources Within the Proper Lifetime

Another benefit of keeping tasks inside a scope is that bounded context is inherited consistently. When a scope is opened inside a `ScopedValue` binding, child threads forked in the scope inherit that binding. Because the owner cannot exit `close()` while child threads are still running, the binding will not be restored to its previous state while subtasks are still using it.

Values shared via `ScopedValue` should be immutable, or all access to them must be properly synchronized. Do not pass a shared mutable request context across multiple threads without synchronization rules.

Similarly, if subtasks use connections, files, or bounded resources, ensure the resources remain valid until the tasks complete. The scope manages thread lifetimes; it does not automatically close every resource that tasks open. Subtasks must still use `try-with-resources` or equivalent resource management mechanisms.

## 9. When Should a Background Task Live Independently?

Not every task is a child of a request. Sending an email after order creation, video processing, indexing, or consuming a message queue may continue after the HTTP request has already returned a response. These are background tasks with independent lifetimes.

In such cases, explicitly delegate ownership to a component that outlives the request, for example:

- a service that manages an `ExecutorService` and is responsible for shutting it down when the application stops;
- a durable queue for workers to process and retry after the request finishes;
- a scheduler or workflow engine that manages state, timeouts, and retries.

Do not spawn an independent background task and lose both its handle and error observability mechanisms. There should be logging, retry, timeout, monitoring, and shutdown policies matching the lifetime of its owning component.

Use Structured Concurrency when a subtask is part of the same unit of work and its result needs to be completed, cancelled, or collected before the parent task finishes. Use background work mechanisms when a task is handed off to an independent owner and can legitimately continue after the request.

## 10. Status by Java Version

| JDK | JEP | Structured Concurrency Status |
| --- | --- | --- |
| 19 | [JEP 428](https://openjdk.org/jeps/428) | 1st Incubator |
| 20 | [JEP 437](https://openjdk.org/jeps/437) | 2nd Incubator |
| 21 | [JEP 453](https://openjdk.org/jeps/453) | 1st Preview |
| 22 | [JEP 462](https://openjdk.org/jeps/462) | 2nd Preview |
| 23 | [JEP 480](https://openjdk.org/jeps/480) | 3rd Preview |
| 24 | [JEP 499](https://openjdk.org/jeps/499) | 4th Preview |
| 25 | [JEP 505](https://openjdk.org/jeps/505) | 5th Preview; API shifted to the `open(...)` and `Joiner` model |
| 26 | [JEP 525](https://openjdk.org/jeps/525) | 6th Preview |
| 27 | [JEP 533](https://openjdk.org/jeps/533) | 7th Preview |
| 28 | [JEP 543](https://openjdk.org/jeps/543) | API finalized; no longer requires enabling preview |

As of 29-11-2026, JDK 27 is the GA release with Structured Concurrency in its 7th preview. JDK 28 is in Early Access and has integrated JEP 543 to finalize the API without changing the API shape from the 7th preview. The Early Access build is suitable for testing and upgrade preparation; wait for the GA release before using JDK 28 as a production platform.

If you need to try the API on JDK 27, enable preview at both compile time and runtime:

```bash
javac --release 27 --enable-preview StructuredTaskScopeDemo.java
java --enable-preview StructuredTaskScopeDemo
```

On JDK 28 Early Access with JEP 543, Structured Concurrency is already a stable API so `--enable-preview` is not needed for this feature. Do not reuse old Java 23 preview examples such as `ShutdownOnFailure` or `ShutdownOnSuccess`; the current API uses `StructuredTaskScope.open(...)` and `Joiner`.

## References

- [JEP 480 — Structured Concurrency (Third Preview), JDK 23](https://openjdk.org/jeps/480)
- [JEP 533 — Structured Concurrency (Seventh Preview), JDK 27](https://openjdk.org/jeps/533)
- [JEP 543 — Structured Concurrency, JDK 28](https://openjdk.org/jeps/543)
- [StructuredTaskScope — Java SE 28 Early Access API](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle Java 27 Core Libraries Guide — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [OpenJDK review: Implement JEP 543 and remove preview annotations](https://mail.openjdk.org/archives/list/core-libs-dev@openjdk.org/msg75715.html)
