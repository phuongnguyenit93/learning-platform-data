# Opening a Scope in try-with-resources

`StructuredTaskScope` is designed to be opened inside a `try-with-resources` statement. A scope groups related subtasks into a single unit of work: the parent task forks subtasks, waits for results with `join()`, processes the results, and then exits the block. When the block ends, Java automatically calls `close()` to cancel still-running subtasks and wait for them to finish. As a result, child threads do not keep running outside the lifetime of the work that created them.

In Java 26, Structured Concurrency is **JEP 525 — Sixth Preview**. The API remains in preview in JDK 27 via **JEP 533 — Seventh Preview**. This article uses the current `StructuredTaskScope.open(...)` factory API while highlighting exception and API differences between the two JDKs so you do not mistakenly use examples from older preview rounds when upgrading.

## 1. Why Does the Scope Belong in try-with-resources?

`StructuredTaskScope` is an interface extending `AutoCloseable`. Placing the scope as a resource of `try-with-resources` establishes a clear lifetime boundary:

1. `open()` creates the scope and assigns the current thread as the **owner thread**.
2. The owner calls `fork()` to run subtasks in the scope.
3. The owner calls `join()` to wait for results according to the scope's policy.
4. The owner processes results after joining.
5. Upon leaving the block, Java automatically calls `close()`; the scope cancels remaining unfinished work and waits for child threads to terminate.

By default, each `fork()` creates a virtual thread for the subtask. The scope manages not only results but also the lifetime of these threads. Once the block ends, no subtask is permitted to keep running as an independent piece of work outside the scope.

## 2. Opening a Basic Scope with `open()`

The example below simulates an overview page that needs to fetch a user profile and order count from two independent sources. The two tasks can run concurrently because neither depends on the other's result.

```java
import java.util.concurrent.StructuredTaskScope;

public class StructuredScopeDemo {
    record UserProfile(String name) {}
    record OrderSummary(int count) {}

    static UserProfile fetchProfile(String userId) throws InterruptedException {
        Thread.sleep(150); // Simulate interruptible I/O
        return new UserProfile("An");
    }

    static OrderSummary fetchOrders(String userId) throws InterruptedException {
        Thread.sleep(250); // Simulate interruptible I/O
        return new OrderSummary(3);
    }

    static String loadDashboard(String userId) throws InterruptedException {
        try (var scope = StructuredTaskScope.open()) {
            var profileTask = scope.fork(() -> fetchProfile(userId));
            var ordersTask = scope.fork(() -> fetchOrders(userId));

            // Wait for both subtasks to succeed; if one subtask fails,
            // the default policy cancels the remaining subtasks.
            scope.join();

            // Read results only after join completes successfully.
            UserProfile profile = profileTask.get();
            OrderSummary orders = ordersTask.get();

            return profile.name() + " - " + orders.count() + " orders";
        }
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println(loadDashboard("user-42"));
    }
}
```

In this example, `open()` uses the default policy: wait for all subtasks to succeed; if one subtask fails, the scope is cancelled and unfinished subtasks are interrupted. When all succeed, `join()` returns `null`, and individual results are retrieved from `Subtask.get()`.

`Subtask.get()` may only be called by the owner after `join()` and when the corresponding subtask completed successfully. Calling `get()` before `join()` or retrieving the result of a failed subtask violates the API call order.

## 3. What Default Configuration Does `open()` Create?

`StructuredTaskScope.open()` creates a scope with the default configuration:

- Uses a `ThreadFactory` that creates unnamed virtual threads for each subtask.
- Sets no scope name for monitoring.
- Sets no timeout.
- The owner is the thread that called `open()`.
- The default policy waits for every subtask to succeed or cancels when a subtask fails.

Common ways to open a scope:

| Way to Open | Purpose | Value of `join()` |
| --- | --- | --- |
| `StructuredTaskScope.open()` | Uses the default policy; suitable when subtasks have different result types | `null` if all succeed |
| `StructuredTaskScope.open(joiner)` | Selects the result/cancellation policy using `Joiner` | Depends on the Joiner; may be a single result or a list |
| `StructuredTaskScope.open(joiner, configOperator)` | Selects a Joiner and configures name, timeout, or thread factory | Depends on the Joiner and timeout |

JDK 27 adds `open(configOperator)` to use the default policy while customizing configuration without passing a Joiner. This overload does not exist in JDK 26.

## 4. Choosing a Joiner When Opening a Scope

`Joiner` determines when the scope is considered complete, when remaining subtasks need to be cancelled, and what result `join()` returns.

### Waiting for All Subtasks of the Same Result Type

If subtasks return the same type and you want to receive a list of results, use `Joiner.allSuccessfulOrThrow()`:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

static List<String> loadSections() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow())) {

        scope.fork(() -> "profile section");
        scope.fork(() -> "orders section");
        scope.fork(() -> "recommendations section");

        // Returns a list in fork order if all succeed.
        return scope.join();
    }
}
```

This Joiner collects results automatically, so there is no need to retain each `Subtask` handle solely to call `get()`. If any subtask fails, the scope cancels the remaining subtasks and `join()` throws an exception according to the JDK version.

### Needing Only the First Successful Result

When multiple sources can provide the same result and the application only needs the first source to return successfully, use `Joiner.anySuccessfulOrThrow()`:

```java
static String fetchFromFirstAvailable() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {

        scope.fork(() -> queryPrimary());
        scope.fork(() -> queryReplica());

        return scope.join();
    }
}
```

Once one subtask succeeds, the Joiner cancels the remaining subtasks and `join()` returns that successful result. If all fail, `join()` throws an exception. Subtasks must respond to interrupts so the scope can close quickly.

### Subtasks with Different Result Types

If each subtask returns a different type, use the default `open()` or `Joiner.awaitAllSuccessfulOrThrow()`, keep the `Subtask` handles, and retrieve results after `join()`:

```java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow())) {

    var userTask = scope.fork(() -> fetchUser());       // User
    var paymentTask = scope.fork(() -> fetchPayment()); // Payment

    scope.join();

    User user = userTask.get();
    Payment payment = paymentTask.get();
    return new CheckoutContext(user, payment);
}
```

This Joiner waits for all subtasks to succeed without building a combined result list. This is the right approach when result types differ and the owner needs to hold individual handles.

## 5. Customizing Name, Timeout, and Thread Factory

The overload accepting `configOperator` lets you override the default configuration. For example, naming a scope for monitoring and setting a time limit:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

static List<String> loadWithDeadline() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
            config -> config
                    .withName("dashboard-load")
                    .withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(() -> fetchProfileSection());
        scope.fork(() -> fetchOrderSection());

        return scope.join();
    }
}
```

The timeout begins when the scope is opened, not when `join()` is called. If the deadline expires before or during join, the scope is cancelled and unfinished subtasks are interrupted. The Joiner policy determines whether `join()` returns a fallback result or throws an exception on timeout.

You can provide a custom `ThreadFactory` if you need named virtual threads or special thread creation requirements:

```java
var factory = Thread.ofVirtual().name("dashboard-task-", 0).factory();

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
        config -> config.withThreadFactory(factory))) {

    scope.fork(() -> fetchProfileSection());
    scope.fork(() -> fetchOrderSection());
    List<String> sections = scope.join();
}
```

You do not need to create an executor manually just to run ordinary subtasks; if no factory is configured, the scope already creates a virtual thread for each subtask.

## 6. What Happens When the Block Ends?

`try-with-resources` automatically invokes `scope.close()` along every exit path from the block, including `return` or exceptions. `close()` performs these steps:

1. Cancels the scope if it has not already been cancelled.
2. Prevents any new subtasks from starting.
3. Sends an interrupt to threads running unfinished subtasks.
4. Waits for all subtask threads to terminate before allowing the owner to continue past the block.

If `join()` already waited for all subtasks to complete, `close()` mainly finishes closing the scope. If the Joiner cancelled the scope after the first result or an error, `close()` still waits for the interrupted threads to terminate.

This is why the scope must live inside `try-with-resources`: the block defines the exact lexical scope in which subtasks are allowed to live. Do not store a scope in a global field or return a scope to code outside the block for later use.

## 7. Owner, Join, and Close Rules

The following rules are part of the API contract:

- Only the **owner thread** that called `open()` may call `fork()`, `join()`, and `close()`.
- Call all `fork()` operations before calling `join()`; do not fork again after joining.
- After forking subtasks, the owner must call `join()` to obtain the outcome before the scope closes.
- `join()` is called only once to obtain the outcome; it may be called again if the previous call threw `InterruptedException`.
- `Subtask.get()` may only be called after joining and when the subtask is in a successful state.
- If the block is exited after forking without calling `join()`, `close()` still cancels and waits for subtasks, and then throws `IllegalStateException`.

Do not call `close()` manually inside the block when already using `try-with-resources`; Java closes the resource automatically. Manual calls easily produce confusing close orders, and subsequent operations on a closed scope are invalid.

## 8. Cancellation and Interrupt Handling

Cancellation in Structured Concurrency is based on interrupts. It is a signal asking a subtask to stop, not an operation that forcibly kills a thread immediately.

Subtasks should:

- Use interruptible blocking APIs when appropriate.
- Never catch `InterruptedException` and ignore it.
- If unable to propagate the exception, restore the interrupt status with `Thread.currentThread().interrupt()` and exit.
- Release resources in `finally` or `try-with-resources`.

Example:

```java
static String fetchData() throws InterruptedException {
    try {
        // Simulate interruptible waiting work.
        Thread.sleep(5_000);
        return "data";
    } catch (InterruptedException e) {
        // Log or clean up before exiting.
        throw e;
    }
}
```

If a subtask waits indefinitely in an API that does not respond to interrupts, `close()` must also wait for that thread to terminate and can block forever. The scope guarantees not to abandon threads, but cannot force an uncooperative task to stop.

`join()` can throw `InterruptedException` if the owner is interrupted while waiting. When this exception is thrown, the owner's interrupt status has been cleared per the `InterruptedException` contract. If you catch the exception to handle locally without propagating it, consider restoring the interrupt status before exiting:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchData());
    scope.join();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Operation interrupted", e);
}
```

`close()` still waits for child threads to terminate even if the owner thread itself is interrupted while closing; once waiting finishes, close completes with the interrupt status restored.

## 9. Error Handling by JDK Version

The API's exception contract changed between preview rounds. The same `try-with-resources` pattern still applies, but the exception types to handle differ.

| Aspect | JDK 26 — JEP 525, Sixth Preview | JDK 27 — JEP 533, Seventh Preview |
| --- | --- | --- |
| Scope type | `StructuredTaskScope<T,R>` | `StructuredTaskScope<T,R,R_X extends Throwable>` |
| Default `open()` when a subtask fails | Throws `StructuredTaskScope.FailedException` (unchecked) | Throws `ExecutionException` (checked) |
| `join()` | May throw `InterruptedException` and `FailedException` depending on outcome | Throws the Joiner's `R_X` exception type and `InterruptedException` |
| `Joiner.allSuccessfulOrThrow()` | Returns `List<T>` in fork order | Still returns `List<T>` in fork order |
| Joiner taking first successful result | Named `anySuccessfulOrThrow()` | Keeps name `anySuccessfulOrThrow()` |
| Timeout-only configuration without custom Joiner | No separate `open(configOperator)` | Has `open(configOperator)` |
| Custom Joiner timeout handling | `onTimeout()` hook | `timeout()` hook |

In JDK 26, failures under the default policy can be caught as follows:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchProfile());
    scope.fork(() -> fetchOrders());
    scope.join();
} catch (StructuredTaskScope.FailedException e) {
    Throwable cause = e.getCause();
    throw new IllegalStateException("A subtask failed", cause);
}
```

In JDK 27, failures of default `open()` throw the checked `ExecutionException`:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchProfile());
    scope.fork(() -> fetchOrders());
    scope.join();
} catch (java.util.concurrent.ExecutionException e) {
    Throwable cause = e.getCause();
    throw new IllegalStateException("A subtask failed", cause);
}
```

With a Joiner, the exception depends on the policy and can be a type specified by an exception-supplying function. In JDK 27, this exception type is the generic parameter `R_X`; this is an important change to note when implementing a custom `Joiner` or declaring explicit scope types.

## 10. Enabling Preview on JDK 26 and JDK 27

Structured Concurrency is not yet a permanent API. Preview must be enabled at both compile time and runtime, and you must compile and run with the same JDK version.

With JDK 26:

```bash
javac --enable-preview --release 26 -d out src/StructuredScopeDemo.java
java --enable-preview -cp out StructuredScopeDemo
```

With JDK 27:

```bash
javac --enable-preview --release 27 -d out src/StructuredScopeDemo.java
java --enable-preview -cp out StructuredScopeDemo
```

Preview class files are bound to the JDK release they were compiled with. When moving from JDK 26 to JDK 27, recompile and check the exception/API differences noted above.

Older examples using constructors such as `new StructuredTaskScope.ShutdownOnFailure()` or `new StructuredTaskScope.ShutdownOnSuccess()` belong to earlier preview rounds. In the current API, open scopes using the `StructuredTaskScope.open(...)` static factory and select policies with `Joiner`.

## 11. Checklist When Opening a Scope

- [ ] Scope is opened directly inside `try-with-resources`.
- [ ] Appropriate default `open()` or `open(Joiner, ...)` chosen for the desired outcome.
- [ ] All `fork()` calls are made before `join()`.
- [ ] The owner thread is where `fork()`, `join()`, and closing the scope happen.
- [ ] `Subtask.get()` is read only after `join()` succeeds.
- [ ] Every subtask responds to interrupts and releases resources.
- [ ] `InterruptedException` and exceptions are handled according to the target JDK.
- [ ] Preview is enabled at both compile time and runtime.
- [ ] No legacy constructors/Joiners from earlier preview rounds are used.

## Key Takeaways

- `try (var scope = StructuredTaskScope.open())` opens a scope and automatically calls `close()` when the block exits.
- `fork()` starts a subtask; by default each subtask runs on a virtual thread.
- `join()` waits for results according to the Joiner policy; must be called after forking and before the scope closes.
- `close()` cancels remaining work, interrupts unfinished child threads, and waits for them to terminate.
- Subtasks must cooperate with interrupts; otherwise, `close()` can wait indefinitely.
- Only the owner thread may operate on the scope; do not fork after joining.
- Structured Concurrency remains a preview feature: JDK 26 uses JEP 525, JDK 27 uses JEP 533.
- The default exception changed from `FailedException` in JDK 26 to `ExecutionException` in JDK 27.

## References

- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525) — preview version in JDK 26.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — preview version in JDK 27.
- [StructuredTaskScope, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — `open`, `fork`, `join`, `close`, Joiner, and scope configuration.
- [StructuredTaskScope.FailedException, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.FailedException.html) — exception contract in JDK 26.
- [Structured Concurrency, Java SE 26 Core Libraries](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html) — scope usage workflow, Joiners, and timeout.
- [StructuredTaskScope, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — generic exception type, `ExecutionException`, `open(configOperator)` overload, and scope lifecycle.
- [StructuredTaskScope.Joiner, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — standard Joiners and `timeout()` hook.
- [Structured Concurrency, Java SE 27 Core Libraries](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — current practical guide and Joiner policies.
