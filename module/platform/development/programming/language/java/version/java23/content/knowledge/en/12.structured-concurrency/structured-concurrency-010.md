# Closing the Scope and Guaranteeing Subtask Termination

## Objectives

After this lesson, you can:

- Explain why subtasks must not continue running after the parent task leaves the scope.
- Distinguish the responsibilities of `join()` and `close()` in `StructuredTaskScope`.
- Use try-with-resources to close the scope along both successful and exceptional execution paths.
- Understand how `close()` cancels unfinished tasks, sends interrupts, and waits for child threads to finish.
- Write tasks that respond to interruption so that scope closing does not hang.
- Recognize the rules for the owner thread, nested scope closing order, and the requirement to call `join()`.
- Choose a stable alternative using `ExecutorService` when a preview API cannot be used.

## Structured Concurrency Status in Current JDK Releases

Structured Concurrency organizes concurrent tasks into a unit of work with an explicit scope. A parent task opens the scope, creates subtasks, waits for results, and closes the scope before continuing outside. The goal is to ensure subtasks have lifetimes contained within the parent task's lifetime, thereby reducing thread leaks and simplifying task cancellation on failure.

Structured Concurrency went through two incubator rounds in JDK 19–20 and seven preview rounds from JDK 21 through JDK 27. JEP 543 finalizes the API in JDK 28, keeping the API shape of the seventh preview in JDK 27 unchanged.

As of 29-11-2026, two states should be distinguished:

| JDK Release | Status | How to Use |
|---|---|---|
| JDK 27 — latest GA release | JEP 533, seventh preview. | Preview must be enabled at compile time and runtime; do not treat it as a stable API. |
| JDK 28 — Early Access | JEP 543 has integrated the official API, no longer preview in current EA builds. | Can be tested and used for migration checks; JDK 28 is not yet GA so do not use EA builds as a production release platform. GA is currently scheduled for March 2027. |
| JDK 28 — after GA | Stable Structured Concurrency API under JEP 543. | Can be used as a stable Java SE API without preview flags. |

Examples in this lesson use the final API integrated for JDK 28: `StructuredTaskScope.open()`, `fork(...)`, `join()`, and `close()`. This API has the same shape as JDK 27's seventh preview. If testing on JDK 27 GA, preview must be enabled:

```bash
javac --enable-preview --release 27 StructuredCloseDemo.java
java --enable-preview StructuredCloseDemo
```

On JDK 28 Early Access or JDK 28 after GA, the JEP 543 API does not require `--enable-preview`; on JDK 28 GA, compile with release 28 like a regular Java program. Because JDK 28 is currently still Early Access, use this build for compatibility testing and re-verify the GA release documentation before shipping. If you must deploy on JDK 27 GA today without accepting preview features, use the stable `ExecutorService` alternative at the end of this lesson.

With JDK 28 Early Access, you can test the code using:

```bash
javac --release 28 StructuredCloseDemo.java
java StructuredCloseDemo
```

## Why Does the Scope Need to Close?

Suppose a request needs to call two independent services: one to fetch user details and another to fetch an order list. The two operations can run concurrently. If one operation fails or the request is cancelled, the other operation should not keep running indefinitely while the parent request has already ended.

`StructuredTaskScope` establishes a lifetime boundary for the group of tasks. Threads created by `fork()` belong to that scope. A scope is not considered closed merely because the parent task already obtained a result or encountered an exception; it only ends after the subtasks have stopped.

```mermaid
flowchart TD
    A[Parent task opens scope] --> B[fork subtasks]
    B --> C[Subtasks run concurrently]
    C --> D[join gets result or failure]
    D --> E[close closes scope]
    E --> F[No subtasks still running]
    F --> G[Parent task continues beyond scope]
```

The key property is that subtasks are not permitted to outlive the parent scope. If any tasks are still running when the scope closes, `close()` tells them to stop and waits for them to finish.

## Distinguishing `join()` and `close()`

The two methods have different responsibilities:

| Method | Responsibility |
|---|---|
| `join()` | Waits for subtasks to reach an outcome according to the scope's policy; returns a result or throws an exception. |
| `close()` | Closes the scope; if unfinished tasks remain, cancels the scope, interrupts those threads, and waits for all to finish. |

With the default `StructuredTaskScope.open()`, `join()` waits for all tasks to succeed or stops early when one task fails. If all succeed, `join()` returns `null`; if a task fails, it throws `ExecutionException` with one failed task's exception as the cause and cancels the remaining tasks. When multiple tasks fail together, do not rely on a specific order of which exception is selected.

`join()` does not replace `close()`. After obtaining the outcome, the scope still needs to be closed. Conversely, `close()` does not return task results. It ensures the lifecycle ends and cleans up still-running tasks.

## Using try-with-resources to Close the Scope

`StructuredTaskScope` implements `AutoCloseable`, so the scope should be opened in try-with-resources. Java invokes `close()` when leaving the block, even if the block exits via `return` or an exception.

Complete example using the final API in JDK 28 Early Access; the same API shape exists in JDK 27's seventh preview:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class StructuredCloseDemo {
    record Dashboard(String user, List<String> orders) {}

    static String fetchUser() throws InterruptedException {
        Thread.sleep(200);
        return "Alice";
    }

    static List<String> fetchOrders() throws InterruptedException {
        Thread.sleep(300);
        return List.of("A-100", "A-101");
    }

    static Dashboard loadDashboard()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var userTask = scope.fork(() -> fetchUser());
            var ordersTask = scope.fork(() -> fetchOrders());

            scope.join();

            return new Dashboard(userTask.get(), ordersTask.get());
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        System.out.println(loadDashboard());
    }
}
```

Two `fork()` calls start two subtasks. `join()` waits for the outcome. When both succeed, the program reads the results with `Subtask.get()`. When exiting the block, try-with-resources calls `close()`; if the tasks have already finished, no work remains to wait for.

The example uses JDK 28's final API and is compatible with JDK 27's seventh preview; do not use older classes or factories from earlier preview rounds. `StructuredTaskScope.open()` creates a virtual thread for each subtask by default.

## What Does `close()` Do When Tasks Are Still Running?

Under the final API contract in JDK 28, `close()` executes in this order:

1. If `join()` has not completed with an outcome, `close()` cancels the scope if it has not already been cancelled.
2. Cancelling the scope sends interrupts to threads executing incomplete subtasks and prevents new tasks from starting in the scope.
3. `close()` waits for all threads created in the scope to terminate.
4. Only after those threads finish does `close()` complete and the parent task proceed beyond the block.

If `join()` already completed with an outcome, `close()` does not need to initiate cancellation again; it still ensures the scope's threads have terminated before returning. In JDK 27's seventh preview, the `close()` specification described cancelling the scope before waiting if it was not already cancelled. JDK 28's refinement is that cancellation is initiated only when `join()` has not completed with an outcome. In both releases, the essential boundary remains that no subtask continues running after `close()` completes.

If the parent thread is interrupted while `close()` is waiting, `close()` continues waiting until child threads finish; before returning, it restores the parent thread's interrupted status.

This is a lifecycle guarantee, not a mechanism for forcibly killing threads. Java sends an interrupt signal; subtasks must cooperate and terminate. If a task ignores interrupts or waits forever in an uninterruptible operation, `close()` may wait indefinitely.

## Writing Subtasks That Respond to Interruption

Subtasks should use interruptible APIs where appropriate, propagate `InterruptedException`, or clean up and rethrow the exception. Do not catch the exception and ignore it.

```java
static String fetchRemoteData() throws InterruptedException {
    try {
        while (true) {
            checkAndReadNextChunk();
            if (allDataReceived()) {
                return "complete";
            }
        }
    } catch (InterruptedException ex) {
        releaseRequestResources();
        throw ex;
    }
}
```

In this example, `checkAndReadNextChunk()` represents an I/O operation capable of throwing `InterruptedException`; the remaining business functions are supplied by the application. When the scope sends an interrupt, the task exits the processing loop, releases resources, and propagates the exception so the thread finishes.

If using a CPU-bound loop with no interruptible operations, check the interrupt flag periodically:

```java
static void calculate() throws InterruptedException {
    while (hasMoreWork()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }

        calculateNextPart();
    }
}
```

Avoid writing `catch (InterruptedException ignored) {}` and continuing work. That prevents the scope from closing promptly and can hang the parent request at `close()`.

## When a Subtask Fails

With the default scope, if a subtask fails, `join()` throws `ExecutionException` and the scope cancels the remaining subtasks. Even so, an exception from `join()` does not make `close()` skip the wait step.

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchUser());
    scope.fork(() -> fetchOrders());

    scope.join();
} catch (ExecutionException ex) {
    System.err.println("A subtask failed: " + ex.getCause());
}
```

When `join()` throws `ExecutionException`, Java exits the block and calls `close()`. The scope has already been cancelled under the default policy; `close()` still waits for remaining threads to terminate before the program enters the outer `catch`. Therefore, `catch` does not run while subtasks of the scope are still active.

If a subtask does not respond to interrupts, `catch` can be delayed because `close()` cannot yet finish. Design subtasks with clear stop points and I/O-layer timeouts suited to system requirements.

## What Happens When the Parent Task Encounters an Error Before `join()`?

After calling `fork()`, the owner must attempt to call `join()` to obtain an outcome. Both JDK 27's seventh preview API and JDK 28's final API specify that `close()` throws `IllegalStateException` after closing the scope if the owner forked tasks without calling `join()`.

This means try-with-resources still closes the scope and waits for child threads, but skipping `join()` violates the usage protocol. If the try body also throws an exception, the exception raised by `close()` is recorded by Java as suppressed per try-with-resources rules; the original exception remains the primary exception.

Structure control flow so that after the fork phase there is always an attempt to call `join()`. If `join()` is interrupted, that exception reports that waiting was interrupted; when try-with-resources closes the scope, `close()` cancels and waits for the remaining tasks.

## Owner Thread Rules and Nested Scope Closing Order

`fork()`, `join()`, and `close()` may only be called by the owner thread — the thread that opened the scope. Subtasks must not close the parent scope themselves. In addition:

- Do not call `fork()` after the owner has called `join()`.
- `join()` may only be called once to get an outcome, unless the previous call threw `InterruptedException`.
- Use try-with-resources for each scope to guarantee nested scopes close in the reverse order in which they were opened.
- If attempting to close an outer scope before an inner nested scope has closed, the runtime closes nested scopes in reverse order and then throws `StructureViolationException` to report the structural violation. This rule applies in JDK 27 preview and JDK 28's final API.

Example of a proper nested structure:

```java
try (var outer = StructuredTaskScope.open()) {
    var child = outer.fork(() -> {
        try (var inner = StructuredTaskScope.open()) {
            var detail = inner.fork(() -> fetchDetail());
            inner.join();
            return detail.get();
        }
    });

    outer.join();
    System.out.println(child.get());
}
```

Scope `inner` is closed on the thread executing the subtask before the subtask finishes. Then `outer`'s owner joins and closes the outer scope. Each scope is closed by its exact owner thread.

## Interaction with Scoped Values

JDK 27 preview and the final API in JDK 28 allow current `ScopedValue` bindings to be captured by the scope when opened. Forked subtasks inherit those bindings. Because `close()` prevents the parent task from proceeding until all subtasks finish, the parent task's binding is not restored before subtasks stop using it.

To preserve proper structure, bind `ScopedValue` before opening `StructuredTaskScope`, and only then fork tasks. If a scope is opened first and the binding is changed afterward and forked under the new binding, JDK 27 preview or JDK 28 may throw `StructureViolationException` because the bindings at fork time do not match the bindings captured when the scope was opened.

Note: this mechanism is part of the `StructuredTaskScope` preview in JDK 27. Values shared across threads should be immutable, or any mutable access must be properly synchronized.

## Stable Alternative When Deploying on JDK 27

When a system must run on JDK 27 GA and cannot accept preview features, `ExecutorService` is the stable choice. This API has implemented `AutoCloseable` since JDK 19. You can use try-with-resources to ensure the executor stops accepting new tasks and waits for submitted tasks to finish:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

static Dashboard loadDashboardWithExecutor()
        throws InterruptedException, ExecutionException {
    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        var user = executor.submit(() -> fetchUser());
        var orders = executor.submit(() -> fetchOrders());

        return new Dashboard(user.get(), orders.get());
    }
}
```

`ExecutorService.close()` performs an orderly shutdown and waits for submitted tasks to complete. This is a stable API requiring no preview flags. However, `ExecutorService` does not provide full structured cancellation policies and outcomes via `join()` like `StructuredTaskScope`; when a task fails, the application must decide on its own whether to cancel the remaining `Future` instances. Once JDK 28 reaches GA, prefer the stable `StructuredTaskScope` API if the problem requires parent-child binding, join policies, and scope-based task cancellation.

| Need | Suitable Approach |
|---|---|
| Running on JDK 27 GA using only stable APIs | `ExecutorService` in try-with-resources. |
| Experimenting with Structured Concurrency on JDK 27 GA | `StructuredTaskScope` with `--enable-preview` for both compile and runtime. |
| Testing the finalized API on JDK 28 Early Access | `StructuredTaskScope` without preview flags; only for pre-GA evaluation. |
| Releasing on JDK 28 GA and later | `StructuredTaskScope` as a stable API under JEP 543. |

Do not treat `ExecutorService` as a full replacement for Structured Concurrency. It provides an executor lifecycle and task management mechanism; parent-child structure, join rules, and cancellation policies still need to be organized by the application.

## Common Mistakes

- **Calling `join()` and forgetting to close the scope:** `join()` obtains the outcome; try-with-resources calls `close()` to end the scope's lifecycle.
- **Thinking `close()` only releases an object:** it cancels unfinished tasks, sends interrupts, and waits for all child threads to finish.
- **Catching and ignoring `InterruptedException` in a subtask:** the task may not finish, causing `close()` to wait indefinitely.
- **Assuming `close()` forcibly kills threads immediately:** interrupting is a cooperative request, not forced thread termination.
- **Forking and exiting the block without calling `join()`:** the scope is still closed, but `close()` throws `IllegalStateException` after closing.
- **Calling `fork`, `join`, or `close` from another thread:** these operations are reserved for the owner thread.
- **Closing an outer scope before an inner scope closes:** closing order is violated and `StructureViolationException` may be thrown.
- **Using APIs from older previews:** use the exact `open/fork/join/close` of JDK 27 seventh preview or JDK 28 final; do not copy `ShutdownOnFailure` or `ShutdownOnSuccess` examples from earlier preview rounds.
- **Forgetting to distinguish JDKs:** JDK 27 GA requires `--enable-preview`; JDK 28's API under JEP 543 is finalized and does not need this flag. JDK 28 EA builds are still evaluation builds, not GA releases for shipping.

## Conclusion

In Structured Concurrency, `close()` is the boundary guaranteeing subtasks do not outlive the scope. When cancellation is needed, the scope sends interrupts and waits for all child threads to finish; try-with-resources ensures this step executes whether the block body returns or throws an exception. Subtasks must respond to interruption so closing does not hang. Always call `join()` after forking, and close scopes on the proper owner thread and in proper nesting order. As of 29-11-2026, JDK 27 GA still requires preview, while JEP 543 has finalized the API in JDK 28 Early Access; wait for JDK 28 GA to use this API in production without enabling preview. When JDK 27 GA must be used without accepting preview, `ExecutorService` is the stable option for managing executor lifecycles, though the application must organize cancellation and error-handling policies itself.

## References

- [Java SE 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — preview status, `join()`, `close()`, owner thread, cancellation, interruption, and nested scope contracts.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — status of Structured Concurrency in JDK 27.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — API finalization in JDK 28 after seven preview rounds.
- [Java SE 28 Early Access API — `StructuredTaskScope`](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — finalized API contract in JDK 28 EA builds; EA documentation remains subject to change.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirms Structured Concurrency as the seventh preview.
- [Oracle Java 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — how to enable preview at compile and run time, along with cross-version compatibility warnings.
- [Java SE 27 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — stable `AutoCloseable` API and executor lifecycle management.
- [JDK Releases](https://ops.java/releases/) — expected GA schedule for JDK 28.
