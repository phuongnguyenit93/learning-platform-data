# Scope Ownership and Restrictions on Operations from Other Threads

*API status verified as of 27/11/2026.*

Structured Concurrency groups related subtasks into an execution scope with an explicit lifetime. In Java 26, the `StructuredTaskScope` API continues in its **sixth preview** under JEP 525; in Java 27, it continues in its **seventh preview** under JEP 533. Both versions require a single thread to own the scope. Only the thread that opened the scope may invoke lifecycle-control operations such as `fork()`, `join()`, and `close()`.

Threads executing subtasks do not become owners of the parent scope. They carry out the assigned work, return results via `Subtask`, and finish within the scope's lifetime. The owner waits for results using `join()`, reads results via `Subtask.get()` after joining, and then closes the scope. This rule ensures that creation, waiting, cancellation, and termination of the task group occur within the same coordinating flow.

## 1. Who Is the Scope Owner?

The scope owner is the thread that calls one of the `StructuredTaskScope.open(...)` factories to open the scope. Ownership remains bound to that thread throughout the scope's lifetime.

Example:

```java
try (var scope = StructuredTaskScope.open()) {
    var user = scope.fork(() -> loadUser("42"));
    var orders = scope.fork(() -> loadOrders("42"));

    scope.join();

    return new Dashboard(user.get(), orders.get());
}
```

The thread running the snippet above is the owner. The two `fork()` calls create two subtasks running concurrently on separate threads (virtual threads by default). The owner thread continues coordinating, calls `join()` to wait, reads results, and exits the `try` block to close the scope.

The fact that a subtask runs on another thread does not transfer scope ownership. The owner remains the thread that called `open()`, even while the owner is temporarily waiting inside `join()`.

A scope should typically be opened, used, and closed within the same method or `try-with-resources` block. This structure makes clear who is responsible for waiting on child tasks and guarantees tasks do not outlive the parent work.

## 2. Operations Only the Owner May Call

The API specifies that the following control operations may only be called from the thread owning the scope:

| Operation | Who May Call? | Purpose |
|---|---|---|
| `open(...)` | Thread creating the scope | Opens the scope and establishes the owner |
| `fork(task)` | Owner | Registers and starts a subtask in the scope |
| `join()` | Owner | Waits for results according to the scope's policy |
| `close()` | Owner | Closes the scope, cancels remaining work if needed, and waits for child threads to finish |
| `Subtask.get()` | Owner after join when subtask succeeded | Reads the subtask's result |
| `Subtask.exception()` | Owner after join when subtask failed | Reads the subtask's exception |

If another thread calls `fork()`, `join()`, or `close()`, the API throws `WrongThreadException`. Reading results via `Subtask.get()` or `exception()` is likewise restricted by ownership and completion state.

Do not assume that merely holding a reference to a scope gives any thread the right to control it. A scope is a thread-confined resource by ownership; passing a scope reference through an executor or callback does not transfer this right.

## 3. Why Cannot a Subtask Control the Parent Scope?

A scope represents one parent task and its child tasks. The owner thread is responsible for the entire group's lifetime. If a subtask could arbitrarily call `fork()`, `join()`, or `close()` on the parent scope, that structure would lose clear boundaries:

- A subtask could create additional work after the owner has already started waiting for results.
- A subtask could close the scope while the owner is still processing other results.
- Multiple threads could concurrently decide to finish or wait on the same group of tasks.
- Control flow and completion time of the parent task would become hard to determine.

Therefore, a subtask only executes the Callable/Runnable assigned by the owner. If a subtask needs to split up its own work, it can open a child scope. In that case, the thread running the subtask becomes the owner of that child scope, not the owner of the parent scope.

Nesting forms a tree of work:

```mermaid
flowchart TD
    O["Thread A: parent scope owner"] --> S1["Subtask 1 runs on thread B"]
    O --> S2["Subtask 2 runs on thread C"]
    S1 --> N["Thread B opens child scope"]
    N --> N1["Child subtask runs on thread D"]
    N --> N2["Child subtask runs on thread E"]
```

Thread B can open and manage child scope N. However, thread B cannot call `fork()`, `join()`, or `close()` on the parent scope owned by thread A.

## 4. Correct Example: Owner Coordinates, Subtasks Only Do Work

The following example loads user info and order count concurrently. This uses Java 27 API syntax:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String id, String name) {}
record OrderSummary(String userId, int count) {}
record Dashboard(User user, OrderSummary orders) {}

public class DashboardService {
    static User loadUser(String id) throws InterruptedException {
        Thread.sleep(100);
        return new User(id, "An");
    }

    static OrderSummary loadOrders(String id) throws InterruptedException {
        Thread.sleep(150);
        return new OrderSummary(id, 3);
    }

    static Dashboard loadDashboard(String id)
            throws InterruptedException, ExecutionException {

        try (var scope = StructuredTaskScope.open()) {
            var userTask = scope.fork(() -> loadUser(id));
            var ordersTask = scope.fork(() -> loadOrders(id));

            // Only the owner calls join().
            scope.join();

            // Only the owner reads results after join succeeds.
            return new Dashboard(userTask.get(), ordersTask.get());
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadDashboard("42"));
    }
}
```

Flow of execution:

1. The thread calling `loadDashboard()` opens the scope and becomes the owner.
2. The owner calls `fork()` twice. Each call starts a subtask on a default virtual thread.
3. The two subtasks execute `loadUser()` and `loadOrders()`; they do not control the parent scope.
4. The owner calls `join()` to wait for the default policy: all subtasks must succeed or one subtask fails.
5. When join succeeds, the owner calls `get()` on each `Subtask` to retrieve the result.
6. The `try` block ends; the owner closes the scope. All child threads have terminated before execution moves past this block.

Here `join()` returns `null` when all subtasks succeed under the default policy. If a subtask fails, `join()` throws `ExecutionException` in JDK 27 and the scope cancels still-running subtasks.

## 5. Wrong Example: Calling fork from Another Thread

The following snippet compiles, but violates the ownership rule at runtime:

```java
try (var scope = StructuredTaskScope.open()) {
    Thread.ofVirtual().start(() ->
            scope.fork(() -> loadUser("42"))
    );

    scope.join();
}
```

The thread opening the scope is the thread running the `try` block. The lambda passed to `Thread.ofVirtual().start()` executes on a different virtual thread. When that virtual thread calls `scope.fork()`, the call does not originate from the owner and is rejected with `WrongThreadException`.

The fix is to let the owner call `fork()` directly:

```java
try (var scope = StructuredTaskScope.open()) {
    var user = scope.fork(() -> loadUser("42"));
    var orders = scope.fork(() -> loadOrders("42"));

    scope.join();
    return new Dashboard(user.get(), orders.get());
}
```

You do not need to spawn an external thread just to call `fork()`; `fork()` itself creates the thread running the subtask. If you need another executor or thread pool, that is a different execution model and does not make an external thread the owner of the scope.

## 6. Do Not Read Subtask Before the Owner Joins

The object returned from `fork()` is a handle for the owner to track a subtask. Results must not be read arbitrarily while the task is still running.

Valid workflow:

```java
try (var scope = StructuredTaskScope.open()) {
    var user = scope.fork(() -> loadUser("42"));

    scope.join();

    User result = user.get();
    System.out.println(result);
}
```

Calling `get()` before the owner joins or from a non-owner thread misuses the API contract. After joining, `get()` is valid only if the subtask completed successfully. If the subtask failed, the owner can read the exception via `exception()` after join, as permitted by the API state.

Do not use `Thread.sleep()` or polling to guess whether a subtask is done. `join()` is the synchronization point designed for the owner to receive the outcome of the task group.

## 7. `join`, Failures, and Cancelling Remaining Subtasks

With the default scope, the join policy waits for all subtasks to succeed or one subtask to fail. When a subtask fails, the scope is cancelled and unfinished subtasks are requested to stop via interrupt.

Interrupt-based cancellation is a cooperative mechanism. The JVM does not forcibly stop threads immediately. Subtasks must use interruptible operations and exit early when they receive the signal.

Example of a subtask preserving interrupt status when catching `InterruptedException`:

```java
static User loadUser(String id) throws InterruptedException {
    try {
        return callRemoteService(id);
    } catch (InterruptedException e) {
        // Preserve the interrupt signal and exit the task.
        Thread.currentThread().interrupt();
        throw e;
    }
}
```

If the library being called does not respond to interrupts or the subtask swallows the signal and keeps running, closing the scope can be delayed. `close()` always waits for subtask threads to finish; it does not allow child work to stay alive after the owner passes the scope close point.

If the owner called `fork()` and exited the `try` block without attempting to call `join()`, `close()` still cancels unfinished subtasks and waits for them to terminate, then throws `IllegalStateException` to report that the owner skipped retrieving the outcome. Therefore, `try-with-resources` guarantees cleanup but does not replace the mandatory `join()` call after forking.

Do not catch `InterruptedException` and ignore it. If operations can recover, define a clear policy; otherwise, terminate the subtask and preserve the appropriate interrupt status.

## 8. Timeout Is a Scope Policy, Not Permission to Close from Another Thread

The Java 27 API allows configuring a timeout when opening a scope. The timeout begins when the scope is opened. If the deadline expires before or while `join()` is waiting, the scope is cancelled and `join()` finishes according to the Joiner policy. With the default Joiner, `join()` throws `ExecutionException` with `CancelledByTimeoutException` as its cause.

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String fetchWithTimeout()
        throws InterruptedException, ExecutionException {

    try (var scope = StructuredTaskScope.open(
            config -> config.withTimeout(Duration.ofSeconds(2)))) {

        var first = scope.fork(() -> fetchPrimary());
        var second = scope.fork(() -> fetchReplica());

        scope.join();

        return first.get() + " / " + second.get();
    }
}
```

Timeouts give the scope a waiting time limit per policy, without turning cancellation into forced termination. Subtasks still must respond to interrupts; when leaving the scope, the owner still waits for them to finish in `close()`.

If you need a different result policy, Java 27 provides `StructuredTaskScope.Joiner`. For example, `Joiner.anySuccessfulOrThrow()` lets the owner obtain the first successful result and cancel the remaining subtasks. Joiners are configured when opening the scope; a subtask does not choose or alter the join policy of the parent scope.

## 9. Nesting Scopes Properly

A subtask can open its own scope to split up the portion of work it owns. The thread running that subtask becomes the owner of the child scope:

```java
static Dashboard loadDashboard(String id)
        throws InterruptedException, ExecutionException {

    try (var parent = StructuredTaskScope.open()) {
        var dashboard = parent.fork(() -> {
            try (var child = StructuredTaskScope.open()) {
                var user = child.fork(() -> loadUser(id));
                var orders = child.fork(() -> loadOrders(id));

                child.join();
                return new Dashboard(user.get(), orders.get());
            }
        });

        parent.join();
        return dashboard.get();
    }
}
```

In this example:

- The thread calling `loadDashboard()` owns `parent`.
- The `dashboard` subtask runs on its own thread and owns `child`.
- The child thread only calls `fork()`, `join()`, and `close()` on the child scope.
- The parent owner reads the `dashboard` subtask result only after `parent.join()` succeeds.

When the child scope closes, all its subtasks must finish before the parent subtask proceeds. When the parent scope closes, the parent subtask must finish before the parent owner proceeds. This rule preserves the tree structure and nested lifetimes.

## 10. Sharing Data Between Owner and Subtasks

Owner actions prior to forking have a happens-before relationship with actions inside the subtask. Subtask results and actions are likewise safely published to the owner when the owner receives the outcome via `join()` or `Subtask.get()`.

Even so, do not use a shared mutable object as an uncontrolled data-exchange buffer. Prefer:

- Passing input data via captured variables that do not mutate while subtasks run.
- Returning results via `Callable` return values and `Subtask` handles.
- Using records or immutable objects to represent shared data.
- If sharing mutable state is unavoidable, using proper synchronization and clearly defining which thread owns each piece of state.

Being the scope owner manages lifetimes; it does not mean the owner can concurrently read or modify arbitrary objects of a subtask without synchronization.

## 11. API Differences Between Java 26 and Java 27

Structured Concurrency remains in preview in both versions. Java 27 changed the API types and default exception, so Java 26 examples should not be copied into JDK 27 without checking.

| Aspect | Java 26 – JEP 525, Preview 6 | Java 27 – JEP 533, Preview 7 |
|---|---|---|
| Scope type | `StructuredTaskScope<T, R>` | `StructuredTaskScope<T, R, R_X extends Throwable>` |
| Opening default scope | `StructuredTaskScope.open()` | `StructuredTaskScope.open()` |
| Result when all succeed | `join()` returns `null` under default policy | `join()` returns `null` under default policy |
| A subtask fails | `join()` throws `StructuredTaskScope.FailedException` | `join()` throws `ExecutionException` |
| Scope owner | Thread calling `open()` | Thread calling `open()` |
| Right to call `fork/join/close` | Owner only | Owner only |
| Default thread running subtasks | Virtual thread | Virtual thread |

Java 26 has two type parameters on the scope and uses `FailedException` in its default policy. Java 27 adds a type parameter describing the exception type `join()` may throw; the default factory uses `ExecutionException`. Using `var` when opening a scope avoids coupling application code to the preview API's number of type parameters.

Do not use legacy constructors or subclasses such as `ShutdownOnFailure` or `ShutdownOnSuccess` from earlier preview rounds. The current API opens scopes with `open()` and configures policies with `Joiner`.

## 12. Compiling and Running with the Right JDK

Structured Concurrency resides in the standard `java.base` module, yet the API remains in preview. `--add-modules` is not needed; preview must be enabled for both compiler and runtime.

With JDK 26:

```bash
javac --enable-preview --release 26 -d out26 StructuredConcurrencyDemo.java
java --enable-preview -cp out26 StructuredConcurrencyDemo
```

With JDK 27:

```bash
javac --enable-preview --release 27 -d out27 StructuredConcurrencyDemo.java
java --enable-preview -cp out27 StructuredConcurrencyDemo
```

Do not run Java 26 preview class files on a Java 27 runtime or vice versa. Preview features are tied to the exact release; `--enable-preview` is not a backward-compatibility mechanism.

Before troubleshooting errors, confirm both tools use the intended JDK:

```bash
javac -version
java -version
```

If a module or library uses this API, the entire build and test pipeline must align on JDK version and preview flags. Do not enable preview across an entire production product merely to test one example; isolate the experimental area and prepare an alternative if the API changes or is removed.

## 13. Design Rules to Keep

- Open the scope on the exact thread responsible for coordinating and closing it.
- Call `fork()` from the owner; pass a Callable/Runnable for the subtask to do its portion of work.
- Only the owner calls `join()` and processes results after joining.
- Do not pass the parent scope to a subtask for the subtask to invoke control methods.
- Do not read `Subtask.get()` before `join()` succeeds.
- Let subtasks respond to interrupts and release resources when cancelled.
- Use `try-with-resources` to close the scope according to lexical lifetime.
- Use a child scope if a subtask needs to break down its own work.
- Share immutable data; synchronize if mutable state must be used.
- Clearly label examples as JDK 26 preview 6 or JDK 27 preview 7, especially regarding generic types and `join()` exceptions.

Structured Concurrency makes parent-child relationships between tasks explicit and allows thread lifetimes to be observed, awaited, and cancelled as a unit. The owner rule is the foundation of the model: one thread coordinates the scope, while other threads execute subtasks and return results to the owner.

## References

1. [JEP 525 – Structured Concurrency (Sixth Preview, Java 26)](https://openjdk.org/jeps/525)
2. [Oracle Java SE 26 API – StructuredTaskScope](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
3. [Oracle Java SE 26 – Structured Concurrency](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html)
4. [JEP 533 – Structured Concurrency (Seventh Preview, Java 27)](https://openjdk.org/jeps/533)
5. [Oracle Java SE 27 API – StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
6. [Oracle Java SE 27 – Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
7. [Oracle – Preview Features, Java 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
