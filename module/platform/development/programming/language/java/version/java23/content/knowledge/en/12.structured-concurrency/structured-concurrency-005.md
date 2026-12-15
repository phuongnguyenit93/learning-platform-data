# Forking Tasks, Joining, and Reading Results by Contract

Structured Concurrency groups related subtasks into a scope with an explicit lifetime. A parent task opens a `StructuredTaskScope`, calls `fork()` to run independent work concurrently, calls `join()` to wait and receive an outcome according to the selected policy, and then closes the scope. As a result, errors and task cancellation are handled at the group level; the parent task does not leave the scope while child threads are still running.

## Version Status to Know

Structured Concurrency was introduced as a third preview in Java 23 (JEP 480) and continued through previews in Java 24 through Java 27. JDK 27 is the seventh preview (JEP 533). JEP 543 finalized the feature and was integrated into JDK 28 on 17/10/2026; the final API retains the signatures of the Java 27 preview. As of 29/11/2026, JDK 27 remains the latest GA release, while JDK 28 is in Early Access and expected to reach GA in March 2027. Therefore:

- With JDK 28 Early Access or later GA releases: use the final API without enabling `--enable-preview`.
- With JDK 27 GA: the API is still the seventh preview and requires enabling `--enable-preview` at both compile time and runtime. Use it only when the project intentionally accepts a preview dependency.
- When studying or maintaining older code, avoid copying APIs from previous preview rounds: specialized scope subclasses `ShutdownOnFailure`/`ShutdownOnSuccess` belong to the old design; `FailedException` from the JDK 25/26 previews was replaced by `ExecutionException` starting in JDK 27. The guide below uses the final API contract of JDK 28.

## 1. Three Roles: scope, subtask, and joiner

`StructuredTaskScope<T, R, R_X extends Throwable>` has three type parameters:

- `T`: the common result type that subtasks can return. Each `fork()` call can still infer a specific subtype `U extends T`, so one scope can hold handles of different types such as `Subtask<User>` and `Subtask<List<Order>>`.
- `R`: the result type returned by `join()` according to the joiner's policy.
- `R_X`: the exception type that `join()` can throw under that policy.

`Subtask<T>` is the handle to a forked unit of work. It allows reading the state, result, or exception after the scope owner has called `join()`. `Joiner<T, R, R_X>` defines the completion condition, how results are aggregated, and when remaining subtasks should be cancelled.

A scope is created via `StructuredTaskScope.open(...)` methods and should be managed with `try`-with-resources. The thread calling `open()` is the *owner*: only the owner may call `fork()`, `join()`, and `close()` on that scope. By default, each `fork(Callable)` creates a virtual thread to perform the work; a `ThreadFactory` can be configured if a custom thread creation policy is needed.

## 2. Standard Sequence: open scope, fork, join, read results

The example below fetches user information and an order list from two independent services. The two calls can run concurrently, and then the parent task combines the results into a single object:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

record User(String id, String name) { }
record Order(String id) { }
record Dashboard(User user, List<Order> orders) { }

Dashboard loadDashboard(String userId)
        throws InterruptedException, ExecutionException {

    try (var scope = StructuredTaskScope.open()) {
        Subtask<User> userTask = scope.fork(
                () -> userService.findById(userId));

        Subtask<List<Order>> ordersTask = scope.fork(
                () -> orderService.findByUserId(userId));

        // Wait under the default policy: all succeed or one fails.
        scope.join();

        // Only read results after join() completes successfully.
        return new Dashboard(userTask.get(), ordersTask.get());
    }
}
```

`userService` and `orderService` are application dependencies. The key point of the example is the order of operations:

1. `open()` creates the scope and establishes the current thread as the owner.
2. Each `fork()` starts a subtask and returns a handle with the corresponding result type.
3. `join()` waits for subtasks according to the joiner policy.
4. When `join()` returns normally, the owner uses `get()` to read the results of succeeded subtasks.
5. On exiting the `try` block, `close()` ensures that threads belonging to the scope have finished.

Do not call `get()` immediately after `fork()` to wait individually for each task. `Subtask.get()` is not a waiting operation; it only reads an already-completed result and will throw `IllegalStateException` if the subtask has not completed or did not succeed. `join()` is the synchronization point for the entire group.

## 3. Default Contract of `open()` and `join()`

The parameterless `StructuredTaskScope.open()` uses a default policy equivalent to `Joiner.awaitAllSuccessfulOrThrow()`:

- If all subtasks succeed, `join()` returns `null`.
- If one subtask fails, the scope is cancelled, incomplete subtasks are interrupted, and `join()` throws `ExecutionException` with one failed subtask's exception as the `cause`.
- If the owner thread is interrupted while waiting, `join()` throws `InterruptedException`.

Because the default `join()` returns `null`, the handles returned from `fork()` are where results are read. This is why the previous example keeps `userTask` and `ordersTask`.

When handling errors, inspect `ExecutionException.getCause()` to determine the cause from the subtask. If the method can propagate exceptions to the caller, declare `throws ExecutionException, InterruptedException`. If catching `InterruptedException` to handle locally, you generally need to restore the interrupt status with `Thread.currentThread().interrupt()` before finishing or translating the error.

If multiple subtasks fail nearly simultaneously, do not rely on a specific subtask always being selected as the cause. Treat `cause` as a representative cause returned by the joiner policy.

## 4. Reading Results Correctly According to `Subtask` State

After the owner has joined, `Subtask.state()` indicates the outcome of each task:

| State | Meaning | Permitted API |
| --- | --- | --- |
| `SUCCESS` | Subtask completed successfully | `get()` to obtain the result |
| `FAILED` | Subtask threw an exception/error or failed to start a thread | `exception()` to obtain the cause |
| `UNAVAILABLE` | No result/exception available; may not have run, may still be running, or completed after the scope was cancelled | Do not call `get()` or `exception()` |

Example checking state before reading:

```java
void reportUserTask(Subtask<User> userTask) {
    // Caller must call scope.join() before calling this method.
    switch (userTask.state()) {
        case SUCCESS -> System.out.println(userTask.get());
        case FAILED -> System.err.println(userTask.exception());
        case UNAVAILABLE -> System.err.println("User task has no result");
    }
}
```

With the default `open()` policy, when `join()` returns normally, all subtasks have succeeded, so `get()` can be called directly. If `join()` throws an exception because a subtask failed, execution after the `join()` statement does not continue as a success branch. If you need to collect succeeded, failed, and unavailable statuses together, choose a `Joiner` whose contract returns a list of handles, such as `Joiner.allUntil(...)`, and check `state()` before reading each handle.

Do not call `get()` on a `FAILED` or `UNAVAILABLE` subtask; likewise, do not call `exception()` on a `SUCCESS` subtask. Reading in the wrong state can result in `IllegalStateException`.

## 5. Choosing a Joiner by the Result Type Needed

The Joiner decides what `join()` returns. Three built-in policies usually suffice for common cases:

| Joiner | Behavior | Contract of `join()` | When suitable |
| --- | --- | --- | --- |
| `awaitAllSuccessfulOrThrow()` | Waits for all subtasks to succeed; cancels on error | Returns `null`, or throws `ExecutionException` | Subtasks have different types and need to be read via each handle |
| `allSuccessfulOrThrow()` | Waits for all subtasks to succeed; cancels on error | Returns `List<T>` in fork order, or throws `ExecutionException` | Subtasks share the same result type |
| `anySuccessfulOrThrow()` | Finishes when one subtask succeeds; cancels the rest | Returns the succeeded result, or throws `ExecutionException` if all fail | Querying multiple sources/endpoints and accepting the first successful result |

### Subtasks of the Same Type: Getting a List Directly from `join()`

When all tasks return the same type, `allSuccessfulOrThrow()` eliminates the need to store individual `Subtask` handles:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

List<String> fetchAll(List<Callable<String>> tasks)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allSuccessfulOrThrow())) {
        for (Callable<String> task : tasks) {
            scope.fork(task);
        }
        return scope.join();
    }
}
```

The returned list preserves the order of `fork()` calls, not the order in which subtasks finish. In application code, consider separating `Callable` creation and scope execution into a dedicated method so that Stream pipelines do not become hard to read.

### Subtasks of the Same Type: Getting the First Successful Result

When there are multiple alternative sources and only one valid result is needed, use `anySuccessfulOrThrow()`:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

String fetchFromReplicas(List<Replica> replicas)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>anySuccessfulOrThrow())) {
        for (Replica replica : replicas) {
            scope.fork(replica::fetch);
        }
        return scope.join();
    }
}
```

The Joiner cancels the scope after one subtask succeeds. The remaining subtasks receive an interrupt; cancellation cannot roll back a request already sent to an external system. If every replica fails, `join()` throws `ExecutionException`.

## 6. Reading Individual Errors When Keeping Both Succeeded and Failed Results

The default fail-fast policy stops the scope when a subtask fails. If business logic requires waiting for all subtasks to complete and classifying each outcome individually, use `Joiner.allUntil(_ -> false)` so the scope is not automatically cancelled when a subtask completes. `join()` returns a list of handles in fork order; then read each handle's state:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

void runBatchAndReport() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allUntil(subtask -> false),
            config -> config.withTimeout(Duration.ofSeconds(2)))) {
        scope.fork(() -> fetch("A"));
        scope.fork(() -> fetch("B"));
        scope.fork(() -> fetch("C"));

        List<Subtask<String>> outcomes = scope.join();
        for (Subtask<String> outcome : outcomes) {
            switch (outcome.state()) {
                case SUCCESS -> consume(outcome.get());
                case FAILED -> logFailure(outcome.exception());
                case UNAVAILABLE -> logUnavailable();
            }
        }
    }
}
```

With a predicate that always returns `false`, the joiner does not request cancellation when a subtask completes. The example sets a two-second timeout; if it expires before all subtasks finish, `join()` still returns the list of handles and subtasks without an outcome yet will be in the `UNAVAILABLE` state. This approach is useful for independent batches requiring per-item error reporting, but it is unsuitable if a single failure should stop the entire job immediately.

## 7. Structural Rules That Must Not Be Bypassed

- Only the owner thread may call `fork()`, `join()`, and `close()`; do not hand the scope off to another thread to control.
- Call all `fork()` operations before `join()`. Do not fork more tasks after joining.
- After forking, `join()` must be called to obtain the outcome before exiting the scope. Use `try`-with-resources so the scope is always closed.
- `close()` waits for child threads to finish, even when `join()` throws an error. Subtasks must respond to interrupts; if they ignore interrupts or get stuck in uninterruptible operations, closing the scope may wait for a very long time.
- Do not share mutable state across subtasks without proper synchronization. Prefer returning separate results from each `Callable`, then aggregating them in the owner after `join()`.
- `ScopedValue` bindings active when the scope is opened are inherited by threads running subtasks. If sharing an object via a binding, the object should be immutable or all access must be synchronized.

## 8. Configuring Timeout and Handling Exceptions

You can configure a scope using the `open(UnaryOperator<Configuration>)` overload, for example to name the scope for observability or bound wait time:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

Dashboard loadDashboardWithTimeout(String userId)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            config -> config.withName("load-dashboard")
                            .withTimeout(Duration.ofSeconds(2)))) {
        var user = scope.fork(() -> userService.findById(userId));
        var orders = scope.fork(() -> orderService.findByUserId(userId));
        scope.join();
        return new Dashboard(user.get(), orders.get());
    }
}
```

The timeout starts when the scope is opened. When it expires before or while `join()` is waiting, the scope is cancelled and incomplete subtasks are interrupted; the joiner determines the returned result or exception. For built-in joiners with the `OrThrow` suffix, timeouts are normally represented via `ExecutionException` with `CancelledByTimeoutException` as its cause. Do not treat a timeout as a guarantee that a remote operation has been aborted; the external service may still be processing the request.

## 9. Compiling According to the JDK in Use

JDK 28 Early Access has integrated JEP 543 and uses the final API. With a JDK 28 build containing JEP 543, compile and run without preview flags:

```bash
javac -d out StructuredConcurrencyExample.java
java -cp out StructuredConcurrencyExample
```

JDK 27 GA still provides the API as the seventh preview (JEP 533). If you need to reproduce or maintain code on JDK 27, preview must be enabled at both compile time and runtime:

```bash
javac --enable-preview --release 27 -d out StructuredConcurrencyExample.java
java --enable-preview -cp out StructuredConcurrencyExample
```

Do not mix class files compiled with JDK 27 preview under the assumption that another runtime will support the same preview. When moving to final JDK 28, recompile with JDK 28 and remove the preview flags.

## References

- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543): finalizes Structured Concurrency in JDK 28.
- [StructuredTaskScope — Java SE 28 API (JDK 28 Early Access)](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.html): contract of `open`, `fork`, `join`, `close`, joiner, and scope configuration.
- [StructuredTaskScope.Subtask — Java SE 28 API (JDK 28 Early Access)](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): how to read `state`, `get`, and `exception`.
- [StructuredTaskScope.Joiner — Java SE 28 API (JDK 28 Early Access)](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, `awaitAllSuccessfulOrThrow`, and `allUntil` policies.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): final preview version in JDK 27, with an API compatible with the final release.
- [JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480): preview status of the feature in Java 23.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): expected GA schedule for JDK 28.
