# Scope Owner and Restrictions on Calling `fork`, `join`, and `close`

`StructuredTaskScope` organizes a group of subtasks into a single unit of work with an explicit lifecycle. The thread that opens the scope becomes its *owner*. Only that owner may call `fork()`, `join()`, and `close()`. Subtasks run concurrently on separate threads, but they cannot manage the parent scope themselves.

The three calls have distinct ordering and roles:

- `fork()` creates a subtask. The owner calls `fork()` during the launch phase, before the scope is joined.
- `join()` waits for the outcome of the task group according to the scope's policy. With the default scope, it waits for all tasks to succeed or stops early when a task fails.
- `close()` closes the scope, cancels and interrupts still-running tasks, and then waits for all child threads to finish. If the owner forked at least one task without ever calling `join()`, `close()` still closes and finishes waiting, and then throws `IllegalStateException`.

## Feature Status and Current API

Structured Concurrency was tested across the following stages:

| Java Version | JEP | Status |
|---|---|---|
| Java 19 | JEP 428 | First Incubator |
| Java 20 | JEP 437 | Second Incubator |
| Java 21 | JEP 453 | First Preview |
| Java 22 | JEP 462 | Second Preview |
| Java 23 | JEP 480 | Third Preview |
| Java 24 | JEP 499 | Fourth Preview |
| Java 25 | JEP 505 | Fifth Preview; API significantly redesigned |
| Java 26 | JEP 525 | Sixth Preview |
| Java 27 | JEP 533 | Seventh Preview |
| Java 28 | JEP 543 | Integrated to become an official API; JDK 28 is still Early Access, not yet GA as of 29-11-2026 |

As of 29-11-2026, JDK 27 is the newest GA Java release; Structured Concurrency in JDK 27 is still the seventh preview API. Code running on JDK 27 requires enabling preview at compile time and runtime. JEP 543 has been integrated into JDK 28 Early Access to bring the API out of preview; the final version preserves the JDK 27 API, but JDK 28 is not yet GA and is scheduled for release in March 2027. Therefore, distinguish the environment clearly: JDK 27 GA still needs preview flags; JDK 28 EA with JEP 543 integrated uses the final API without preview flags.

The examples below present the `open()` and `Joiner` API whose shape stabilized in JDK 27 and is kept in JDK 28 under JEP 543. In deployment, use the JDK version approved by the project; do not treat JDK 28 EA as a GA release.

Old examples using constructors like `new StructuredTaskScope.ShutdownOnFailure()` or `new StructuredTaskScope.ShutdownOnSuccess()` belong to preview API versions prior to Java 25. The API was redesigned in JEP 505; do not use the old constructors in modern projects.

## Who Is the Scope Owner?

The owner is the thread that calls the static method `StructuredTaskScope.open()`. Ownership remains bound to this thread throughout the scope's lifetime:

1. The owner opens the scope.
2. The owner calls `fork()` to create subtasks.
3. The owner calls `join()` to receive the result or exception according to the scope's policy.
4. The owner closes the scope, usually automatically via `try-with-resources`.

Another thread cannot call `fork()`, `join()`, or `close()` on behalf of the owner. If called from the wrong thread, the API throws `WrongThreadException`. Passing a reference to the scope into a subtask does not transfer ownership to that subtask.

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> {
        // Invalid: this lambda runs on a child thread,
        // not the thread that opened the scope.
        // scope.fork(() -> doMoreWork());
        // scope.join();
        // scope.close();
        return fetchData();
    });

    scope.join(); // Owner calls this on the thread that opened the scope
}
```

A subtask simply performs its work and returns a result. The owner decides on task creation, waiting for the group of tasks, and closing the scope. This organization keeps the parent–child structure clear and prevents a task from arbitrarily corrupting the group's lifecycle.

## Valid Lifecycle of a Scope

```text
Thread T1 (owner)
    |
    +-- StructuredTaskScope.open()
    |       |
    |       +-- capture context / scoped-value bindings
    |
    +-- fork(task A) --------> Thread T2 runs task A
    |
    +-- fork(task B) --------> Thread T3 runs task B
    |
    +-- join()  <------------- wait according to Joiner policy
    |
    +-- read results / handle errors
    |
    +-- close() -------------- cancel/interrupt if work remains,
    |                           wait for T2 and T3 to finish
    |
    +-- continue after scope
```

`StructuredTaskScope` is designed to be used with `try-with-resources`. The `try` block defines the scope within which subtasks are permitted to exist. When exiting the block, `close()` guarantees that threads created by the scope have finished before the owner flow continues.

## Restrictions on Calling `fork()`

`fork()` creates a subtask in the scope and returns a `Subtask` object as a handle for the owner to read the result after joining.

```java
var subtask = scope.fork(() -> fetchProfile());
```

With the default API, each `fork(Callable)` creates a new thread, by default a virtual thread. `fork(Runnable)` is used for tasks that do not need to return a result. The owner can fork multiple tasks during the launch phase.

Key restrictions:

- Only the owner may call `fork()`.
- `fork()` must not be called after `join()` has returned an outcome, whether the outcome is normal or an exception according to the scope's policy.
- `fork()` must not be called after the scope has closed.
- If the scope has already been cancelled, calling `fork()` does not start a new thread; the returned handle is in the `UNAVAILABLE` state.
- For a scope opened within a `ScopedValue` binding, the current bindings at fork time must match the bindings captured when the scope was opened. Otherwise, the API reports `StructureViolationException`.

Invalid example:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchA());
    scope.join();

    scope.fork(() -> fetchB()); // IllegalStateException: already joined
}
```

Finish listing all tasks before calling `join()`. If after joining you realize more work is needed, open a new scope with its own lifecycle or perform that work sequentially as designed.

## Restrictions on Calling `join()`

`join()` is the synchronization point for the owner to wait for subtasks according to the scope's policy:

```java
scope.fork(() -> fetchProfile());
scope.fork(() -> fetchOrders());

scope.join();
```

With the default `StructuredTaskScope.open()` in JDK 27:

- If all subtasks succeed, `join()` returns `null`.
- If one subtask fails, the scope is cancelled, incomplete tasks are interrupted, and `join()` throws `ExecutionException` with the failed task's exception as the cause.
- If the owner thread is interrupted while waiting, `join()` throws `InterruptedException` and clears the interrupt status upon throwing.

Restrictions:

- Only the owner may call `join()`.
- `join()` may only be called once to get the outcome, unless the previous call threw `InterruptedException`; in that case, the owner may call it again to continue waiting.
- Do not call `fork()` after joining.
- There must be a `join()` call after forking tasks to obtain the outcome. If exiting the scope after forking without ever attempting `join()`, `close()` will throw `IllegalStateException` after closing the scope.

`join()` is not a method for retrieving individual task results. It waits for and returns the outcome of the whole scope. Only after joining succeeds does the owner read results from each `Subtask` via `get()`; if using a Joiner that produces an aggregated result, the owner can receive the result directly from `join()`.

## Restrictions on Calling `close()`

`close()` ends the scope's lifecycle. It is usually called automatically by `try-with-resources`:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchA());
    scope.fork(() -> fetchB());
    scope.join();
}
// close() has already run before execution continues here
```

Behavior of `close()`:

1. Only the owner may call it.
2. If the scope has not yet been cancelled, `close()` cancels the scope and interrupts incomplete tasks.
3. `close()` waits for all child threads to finish before returning.
4. If the owner thread is interrupted while `close()` is waiting, the method continues waiting until the child threads finish, and then restores the owner's interrupt status.
5. If the owner forked tasks without ever attempting `join()`, `close()` throws `IllegalStateException` after closing and waiting for child threads to finish.

Calling `close()` does not substitute for `join()`. `join()` retrieves the outcome according to the policy; `close()` cleans up the lifecycle and ensures no child threads outlive the scope.

Subtasks should respond to interruption and stop quickly when cancelled. If a subtask ignores interrupts or gets stuck in an uninterruptible operation, `close()` may have to wait for a very long time, or even indefinitely.

## Correct Example: fork, join, read results, and close

Example using the default scope to call two services concurrently. `User` and `List<Order>` are two different result types, so the scope uses the `Object` type parameter as the common result type.

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String id, String name) { }
record Order(String id, int total) { }
record Dashboard(User user, List<Order> orders) { }

public class DashboardService {
    public Dashboard loadDashboard(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.<Object>open()) {
            var userTask = scope.fork(() -> fetchUser(userId));
            var ordersTask = scope.fork(() -> fetchOrders(userId));

            // Owner waits for the whole group under the default policy.
            scope.join();

            // Read results only after join.
            User user = userTask.get();
            List<Order> orders = ordersTask.get();

            return new Dashboard(user, orders);
        }
        // try-with-resources calls close() on the owner thread itself.
    }

    private User fetchUser(String userId) {
        return new User(userId, "Lan");
    }

    private List<Order> fetchOrders(String userId) {
        return List.of(new Order("O-100", 250));
    }
}
```

The owner thread opens the scope, forks two tasks, joins, reads the results, and leaves the `try` block. `close()` runs automatically on the same owner thread. If one task fails, the default policy cancels the scope and `join()` throws `ExecutionException`; even then, `close()` guarantees that still-running tasks are interrupted and finish before the method exits.

## Why Must `join()` Be Called Before Leaving the Scope?

`join()` makes it explicit that the owner has waited for the outcome of the task group. If `join()` is omitted:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchA());
    scope.fork(() -> fetchB());
} // close cancels and waits, then throws IllegalStateException
```

The scope is still closed safely: tasks are interrupted and `close()` waits for them to finish. However, because the owner did not attempt `join()`, the API raises `IllegalStateException` to indicate that the program skipped the outcome retrieval point. Do not rely on this exception as a normal control-flow mechanism.

If tasks need to be cancelled due to an error or business condition, let the Joiner policy decide when to cancel and have the owner call `join()` to get the outcome. Then `close()` completes cleanup.

## Nested Scopes and Closing Order

A subtask can open a child scope to further subdivide work. Each child scope has as its owner the thread that opened it. Scopes must be closed in the reverse order in which they were opened: the child scope closes first, the parent scope closes afterward.

```java
try (var parent = StructuredTaskScope.open()) {
    parent.fork(() -> {
        try (var child = StructuredTaskScope.open()) {
            child.fork(() -> fetchPartA());
            child.fork(() -> fetchPartB());
            child.join();
        }
        return processCombinedParts();
    });

    parent.join();
}
```

In this example, the child thread is the owner of `child`; the outer thread is the owner of `parent`. Each owner only manages the scope that thread itself opened. `try-with-resources` ensures `child` closes before the subtask returns its result, and then `parent` joins and closes afterward.

If an owner attempts to close a parent scope while an inner nested scope is still open, the API may close child scopes in reverse order, close the parent scope, and then throw `StructureViolationException`. Keep matching nested open/close structures in source code.

## Combining with ScopedValue

When opening a scope, the owner thread captures the current `ScopedValue` bindings. Tasks forked within the scope inherit those bindings. Because `close()` waits for all subtasks to finish, the parent extent's binding is not restored before subtasks finish using it.

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void handleRequest(String requestId) throws Exception {
    ScopedValue.where(REQUEST_ID, requestId).run(() -> {
        try (var scope = StructuredTaskScope.open()) {
            scope.fork(() -> {
                audit(REQUEST_ID.get()); // Inherits binding when the scope was opened
                return null;
            });
            scope.join();
        }
    });
}
```

Open the scope inside the binding extent that subtasks need to inherit. If a scope is opened first and a ScopedValue is bound afterward, then forked within the new binding, the API detects the structural mismatch and throws `StructureViolationException`. Values shared between threads should be immutable or all access must be synchronized.

## Common Mistakes

| Misuse | Consequence | Correct Practice |
|---|---|---|
| Child thread calls `scope.fork()` | `WrongThreadException` | Only the owner creates subtasks |
| Child thread calls `scope.join()` or `scope.close()` | `WrongThreadException` | Owner manages the scope lifecycle |
| Calling `fork()` after `join()` | `IllegalStateException` | Finish all forking before joining |
| Forking tasks but leaving the scope without attempting `join()` | `close()` throws `IllegalStateException` after cleanup | Call `join()` to obtain the outcome |
| Reading `Subtask.get()` before joining | Subtask state is not guaranteed; API throws `IllegalStateException` | Finish joining before reading results |
| Closing parent scope before child scope | `StructureViolationException` | Close scopes in LIFO order |
| Subtask does not respond to interrupts | `close()` may wait for a very long time | Design tasks with clear stop/cancellation points |
| Using `ShutdownOnFailure` constructor from old examples | Code based on a redesigned preview API | Use current `StructuredTaskScope.open()` and `Joiner` |

## Checklist Before Using a Scope

1. Which thread calls `open()`? That must be the sole thread managing the scope.
2. Have all `fork()` calls completed before the owner calls `join()`?
3. Has the owner called `join()` to receive the outcome?
4. Are `Subtask.get()` results read only after joining and on the owner thread?
5. Does `try-with-resources` ensure `close()` runs on the owner thread?
6. Do subtasks respond to interruption so `close()` does not hang?
7. Are nested scopes closed in the reverse order in which they were opened?
8. If using ScopedValue, is the scope opened inside the exact binding to be inherited?
9. Does the project intentionally enable preview and accept that the API may change in the next JDK?

## Compiling and Running on JDK 27

With JDK 27 GA, Structured Concurrency is still a preview (JEP 533). Preview must be enabled at both compile time and runtime:

```bash
javac --release 27 --enable-preview StructuredScopeDemo.java
java --enable-preview StructuredScopeDemo
```

On JDK 28 Early Access with JEP 543 integrated, this API is final and does not need `--enable-preview`; however, JDK 28 is not yet GA as of 29-11-2026. Do not use constructor-based examples from old preview versions. The current API uses `StructuredTaskScope.open()`, `scope.fork(...)`, `scope.join()`, and `try-with-resources` to close the scope.

## References

- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — preview status in Java 27.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — API finalization in JDK 28, with no API changes relative to JDK 27's seventh preview.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — owner, `open()`, `fork()`, `join()`, `close()`, Joiner, and configuration.
- [Java SE 27 Guide: Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — process of opening scopes, forking, joining, handling results, and closing scopes.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — JDK 27 GA September 2026; JDK 28 expected GA March 2027.
- [JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505) — API redesign in Java 25, moving to `open()` and `Joiner`.
- [JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480) — feature status in Java 23.
