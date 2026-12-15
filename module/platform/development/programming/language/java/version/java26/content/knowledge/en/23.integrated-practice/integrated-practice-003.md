# Testing Timed Task Groups on the Java 27 Preview API

*API status verified against Java SE 27, JEP 533, and Oracle JDK 27.0.1.1 as of 28/11/2026.*

This lab builds a fan-out/fan-in operation: a request needs to fetch a customer profile, shopping cart, and eligibility status from three independent services. The calls run concurrently inside a scope sharing a two-second deadline. If all succeed, the request aggregates the results; if one task fails or the deadline expires, the scope cancels the remaining tasks and reclaims them before the request proceeds.

The API used is `java.util.concurrent.StructuredTaskScope` in JDK 27, part of **Structured Concurrency (JEP 533, Seventh Preview)**. As of the reference date, Java 27 has reached GA and the latest Oracle JDK update is 27.0.1.1; Structured Concurrency itself remains a preview API, not a stable API. The examples below use the exact Java 27 API, not the signatures or exceptions from older previews.

## 1. Lab Objectives

Upon completion, you will be able to:

- Recognize an operation suited for the structured concurrency model.
- Open a scope and launch subtasks using virtual threads.
- Set a shared timeout for an entire group of tasks.
- Wait for results with `join()` and retrieve them with `Subtask.get()`.
- Distinguish subtask failures from timeout failures.
- Understand interrupt-based cancellation and the responsibilities of code inside a subtask.
- Test both the success case and the timeout case on JDK 27.
- Identify the Java 27 API changes compared to the Java 26 preview.

Hypothetical scenario: a checkout page needs three independent pieces of data. None depends on the result of another, so they can be called in parallel. Only when all three calls succeed can the complete result object be constructed.

## 2. What Does Structured Concurrency Solve?

With unstructured concurrency, a parent request typically spawns multiple tasks and keeps `Future` handles or callbacks scattered across different places. If the request times out, fails, or is cancelled, the code must manually track every task so they do not keep running past the request's lifetime.

Structured concurrency groups child tasks into a scope whose lifetime is bound to the parent operation:

- Open the scope in a `try` block.
- Fork subtasks within the scope.
- Call `join()` to wait for results or a termination condition.
- Process the results after joining.
- Close the scope when exiting the block.

The scope acts as a single unit of work. When the scope finishes, subtask threads must terminate before control flow continues outside the scope. This structure helps manage errors, cancellation, and thread observability along parent-child relationships.

In JDK 27, `StructuredTaskScope` creates a virtual thread by default for each forked subtask. Virtual threads are suited for many concurrent I/O tasks, such as calling HTTP services or reading data. They do not automatically make a CPU-bound computation run faster; the benefit comes from managing many I/O-waiting operations with low thread overhead.

## 3. Preview Status and Required JDK Version

| Component | Status as of 28/11/2026 |
|---|---|
| Java 27 | GA released |
| Oracle JDK 27.0.1.1 | Update released on 17/11/2026 |
| Structured Concurrency | JEP 533, Seventh Preview |
| API package | `java.base`, package `java.util.concurrent` |
| Incubator module required? | No |
| Preview flag required? | Yes, both at compile time and runtime |

A preview API has a complete design, specification, and implementation for experimentation, but is not yet a stable API contract. It may change or be removed in a later release. Therefore:

- Use JDK 27 to compile and run this lab.
- Add `--enable-preview` in both steps.
- Do not expose preview APIs in public library contracts or shared artifacts meant for environments without preview enabled.
- Pin the exact JDK build in CI so compile and runtime outcomes are reproducible.
- When moving to another JDK release, re-read the API specification and recompile the source code.

JDK 26 had Structured Concurrency in its Sixth Preview. This lab uses JDK 27's Seventh Preview; do not take a JDK 26 example and assume it compiles unchanged on JDK 27.

## 4. Java 27 API Structure to Know

Core components:

| API | Role |
|---|---|
| `StructuredTaskScope<T, R, R_X>` | Scope managing a group of subtasks |
| `StructuredTaskScope.open(...)` | Opens a scope and configures its policy |
| `Configuration.withTimeout(Duration)` | Sets a deadline for the scope |
| `Configuration.withName(String)` | Names the scope for observability and management |
| `Configuration.withThreadFactory(ThreadFactory)` | Selects how threads running subtasks are created |
| `scope.fork(Callable)` | Launches a subtask that returns a result |
| `scope.fork(Runnable)` | Launches a subtask without a result |
| `scope.join()` | Waits for the task group and returns a result or throws an exception |
| `scope.close()` | Cancels remaining tasks and waits for them to finish |
| `Subtask.get()` | Retrieves the result of a succeeded subtask after joining |
| `Subtask.exception()` | Retrieves the exception of a failed subtask after joining |

In JDK 27, the interface has three type parameters:

- `T`: the result type of each subtask.
- `R`: the result type returned by `join()`.
- `R_X`: the exception type that `join()` may throw.

These three parameters clarify the type contract for results and errors. `StructuredTaskScope` is an owned scope: the thread that opens the scope is the only thread allowed to call `fork`, `join`, and `close`. Subtasks must not directly manipulate their parent's scope.

### Default Configuration

`StructuredTaskScope.open()` creates a scope with:

- An unnamed virtual thread for each `fork` call.
- No scope name.
- No timeout.
- A default policy that waits for all subtasks to succeed; if one subtask fails, the scope is cancelled and `join()` throws `ExecutionException`.

JDK 27 adds an overload `open(UnaryOperator<Configuration>)`, allowing you to customize the default configuration while keeping the default policy. This is a concise way to set a timeout and scope name when all subtasks are required to succeed.

## 5. How Does the Scope Deadline Work?

Set a timeout with `Configuration.withTimeout(Duration)`:

```java
try (var scope = StructuredTaskScope.open(
        config -> config
                .withName("checkout")
                .withTimeout(Duration.ofSeconds(2)))) {
    // Fork subtasks and join.
}
```

Four key points:

1. **The clock starts when the scope opens.** The timeout covers the scope's lifetime; it does not restart when `join()` is called.
2. **One deadline applies to the whole group.** Subtasks share the two-second deadline; this is not a separate two-second timeout per subtask.
3. **When the timeout expires, the scope is cancelled.** Unfinished subtasks are interrupted.
4. **The timeout outcome depends on the Joiner.** With the default policy of `open(configOperator)`, `join()` throws `ExecutionException` whose cause is `StructuredTaskScope.CancelledByTimeoutException`.

For example: if the scope opens at 10:00:00 with a two-second timeout, the deadline is 10:00:02. If code spends 700 ms preparing or forking tasks, the subtasks have roughly 1.3 seconds remaining. Do not interpret the timeout as "wait an additional two seconds starting from join".

## 6. Practice: Aggregating Checkout Data Within Two Seconds

Create `CheckoutPreview.java`. The example simulates three independent services with `Thread.sleep()` to produce controllable delays. In a real application, replace the simulated methods with HTTP/database clients that have their own timeouts.

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record CustomerProfile(String customerId, String displayName) {}
record CartSummary(int itemCount, long totalCents) {}
record Eligibility(boolean allowed) {}

record CheckoutView(
        CustomerProfile profile,
        CartSummary cart,
        Eligibility eligibility) {}

public class CheckoutPreview {

    static CheckoutView loadCheckout(
            String customerId,
            boolean simulateSlowEligibility)
            throws InterruptedException, ExecutionException {

        try (var scope = StructuredTaskScope.open(
                config -> config
                        .withName("checkout-request")
                        .withTimeout(Duration.ofSeconds(2)))) {

            // Three independent calls run concurrently.
            var profile = scope.fork(
                    () -> fetchProfile(customerId));

            var cart = scope.fork(
                    () -> fetchCart(customerId));

            var eligibility = scope.fork(
                    () -> checkEligibility(
                            customerId, simulateSlowEligibility));

            // Default policy: all must succeed.
            // Timeout or subtask failure causes join to throw ExecutionException.
            scope.join();

            // Read results only after join completes successfully.
            return new CheckoutView(
                    profile.get(),
                    cart.get(),
                    eligibility.get());
        }
    }

    private static CustomerProfile fetchProfile(String customerId)
            throws InterruptedException {
        Thread.sleep(250);
        return new CustomerProfile(customerId, "Nguyen An");
    }

    private static CartSummary fetchCart(String customerId)
            throws InterruptedException {
        Thread.sleep(400);
        return new CartSummary(2, 1_250_000);
    }

    private static Eligibility checkEligibility(
            String customerId,
            boolean simulateSlow)
            throws InterruptedException {
        Thread.sleep(simulateSlow ? 5_000 : 350);
        return new Eligibility(true);
    }

    public static void main(String[] args) {
        boolean simulateSlow =
                args.length > 0 && args[0].equalsIgnoreCase("slow");

        try {
            CheckoutView view =
                    loadCheckout("CUS-100", simulateSlow);
            System.out.println("Checkout ready: " + view);

        } catch (ExecutionException e) {
            Throwable cause = e.getCause();

            if (cause instanceof
                    StructuredTaskScope.CancelledByTimeoutException) {
                System.err.println(
                        "Checkout timed out; unfinished calls were cancelled.");
            } else {
                System.err.println(
                        "A checkout subtask failed: " + cause);
            }

        } catch (InterruptedException e) {
            // join() throws InterruptedException and clears interrupt status.
            Thread.currentThread().interrupt();
            System.err.println("Checkout owner was interrupted.");
        }
    }
}
```

In the example:

- `profile`, `cart`, and `eligibility` are three subtasks with different result types.
- `fork()` returns a `Subtask` handle for each task.
- Under the default policy, `join()` waits for all to succeed or stops on failure/timeout.
- After `join()` succeeds, `get()` retrieves the typed result of each subtask.
- `try-with-resources` ensures the scope is closed even when an exception or interruption occurs.

### Running the Success Case

The three simulated tasks take 250 ms, 400 ms, and 350 ms. Because they run concurrently, total time is typically close to the slowest task plus overhead rather than the sum of the three latencies.

```bash
javac --enable-preview --release 27 CheckoutPreview.java
java --enable-preview CheckoutPreview
```

The result is a `CheckoutView` containing the profile, cart, and eligibility status.

### Running the Timeout Case

The `slow` argument makes the eligibility check sleep for five seconds while the scope deadline is two seconds:

```bash
java --enable-preview CheckoutPreview slow
```

When the timeout occurs:

1. The scope transitions to the cancelled state.
2. The thread running `checkEligibility` receives an interrupt.
3. `Thread.sleep()` throws `InterruptedException`, causing the simulated task to exit.
4. `join()` throws `ExecutionException` with `CancelledByTimeoutException` as its cause.
5. On exiting the `try` block, `close()` guarantees that subtasks have terminated before outer code continues.
6. The `catch` block identifies the timeout via its cause and outputs an appropriate message.

Do not treat the moment `join()` detects a timeout as the moment all threads have finished. Cancellation sends an interrupt; actual termination still depends on whether the subtask responds to interrupts.

## 7. Distinguishing Timeout, Subtask Failure, and Interruption

These three situations must be handled separately:

| Situation | Outcome from `join()` under default policy | How to handle |
|---|---|---|
| All subtasks succeed | Returns normally (`null`) | Read `Subtask.get()` |
| One subtask fails | `ExecutionException`, cause is the first error | Log/map cause to a business error |
| Scope timeout | `ExecutionException`, cause is `CancelledByTimeoutException` | Return timeout or business-permitted fallback |
| Owner thread interrupted during join | `InterruptedException` | Restore interrupt status after cleanup |

Example error branching:

```java
catch (ExecutionException e) {
    Throwable cause = e.getCause();

    if (cause instanceof
            StructuredTaskScope.CancelledByTimeoutException) {
        // The shared deadline for the group expired.
    } else if (cause instanceof java.io.IOException io) {
        // A dependent service encountered an I/O error.
    } else {
        // Another subtask failure.
    }
}
```

Do not inspect only the exception message. Use the cause type to distinguish timeouts from child service errors. If you need to map to a business exception, you can use a Joiner overload accepting an exception-supplying function; the function should construct the exception and preserve the original error as its cause.

## 8. Choosing a Joiner Based on Result Requirements

`Joiner` determines when a scope stops and what `join()` returns. JDK 27 includes built-in policies:

| Joiner | On success | When a subtask fails | On timeout |
|---|---|---|---|
| `allSuccessfulOrThrow()` | Returns `List<T>` in fork order | Cancels scope and throws `ExecutionException` | Throws `ExecutionException`, cause is `CancelledByTimeoutException` |
| `awaitAllSuccessfulOrThrow()` | Returns `null`; use `Subtask` handles to read results | Cancels scope and throws `ExecutionException` | Throws `ExecutionException`, cause is `CancelledByTimeoutException` |
| `anySuccessfulOrThrow()` | Returns the result of the first successful subtask | Fails only when all subtasks fail | Throws `ExecutionException`, cause is `CancelledByTimeoutException` |

Use `awaitAllSuccessfulOrThrow()` or the default policy when subtasks have different result types and you need to keep individual handles. Use `allSuccessfulOrThrow()` when all subtasks return the same type and you want a `List` directly.

Example with the same result type:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

static List<String> fetchBoth() throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allSuccessfulOrThrow(),
            config -> config.withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(() -> "price=125000");
        scope.fork(() -> "stock=available");

        // List is in fork order, not completion order.
        return scope.join();
    }
}
```

`anySuccessfulOrThrow()` fits cases with multiple alternative sources where only one good result is needed, such as querying multiple replicas. When one subtask succeeds, the Joiner cancels the remaining subtasks. Do not use this policy for checkout if business rules require all three of profile, cart, and eligibility.

## 9. Task Cancellation Must Cooperate with Interrupts

A timeout does not kill threads immediately. The scope sends an interrupt to threads running unfinished subtasks. Subtasks must respond to that signal.

Guidelines when writing tasks:

- Do not catch `InterruptedException` and ignore it.
- If you cannot handle the interrupt locally, rethrow the exception or restore the interrupt status before exiting.
- For HTTP clients, set request timeouts aligned with the scope deadline.
- For JDBC or other library clients, use the driver/API's own timeout if available.
- Do not hold locks for long durations while waiting on I/O.
- Avoid infinite CPU loops that do not check cancellation state.
- Do not spawn extra threads outside the scope and return immediately.

Example of proper interrupt handling:

```java
static Result callRemote() throws InterruptedException {
    try {
        return doInterruptibleCall();
    } catch (InterruptedException e) {
        // Inform the caller and scope that the task was cancelled.
        throw e;
    }
}
```

If a low-level API does not throw `InterruptedException` and instead returns a status or uses a separate cancellation token, translate the interrupt signal into the corresponding cancellation mechanism. Do not assume every native or blocking library API responds to interrupts.

## 10. Why Can close() Wait a Long Time?

`StructuredTaskScope.close()` cancels the scope if not already cancelled, interrupts unfinished subtasks, and waits for all threads to finish. This is an important guarantee: parent code does not proceed while child tasks are still running outside the scope.

However, it also means `close()` can wait a long time if a subtask:

- Blocks in a non-interruptible API.
- Catches `InterruptedException` and keeps running.
- Calls an HTTP/database client with no timeout that ignores interrupts.
- Waits on a native call with no cancellation mechanism.
- Spawns un-scoped helper tasks without managing their lifecycle.

Therefore, scope deadlines must be paired with dependency timeouts. If a scope has two seconds, each HTTP request should have a request timeout no larger than the remaining budget; do not leave an unbounded socket read expecting `close()` to always return right at two seconds.

A scope timeout bounds when cancellation begins. It is not a guarantee of hard-killing all code at the exact millisecond of the deadline.

## 11. Structural Rules and Scope Ownership

To avoid `StructureViolationException`, `WrongThreadException`, and lifecycle errors:

1. The thread that opens the scope must be the thread calling `fork`, `join`, and `close`.
2. Do not call `fork` after `join` has been called.
3. After forking subtasks, call `join` to collect outcomes before closing the scope normally.
4. Call `Subtask.get()` only after joining and when the subtask succeeded.
5. Call `Subtask.exception()` only after joining and when the subtask failed.
6. Use try-with-resources so the scope closes even if an exception occurs.
7. When using nested scopes, close inner child scopes before outer parent scopes.
8. Do not share the same Joiner instance across multiple scopes.

The scope also captures `ScopedValue` bindings at open time. Bindings are inherited by subtasks. When sharing objects through `ScopedValue`, objects should be immutable or all accesses properly synchronized.

## 12. Key Changes from Java 26 to Java 27

Structured Concurrency has gone through multiple preview rounds. To avoid using outdated examples by mistake, note the following differences:

| Topic | Java 26 – Sixth Preview | Java 27 – Seventh Preview |
|---|---|---|
| `StructuredTaskScope` type | Two type parameters `T, R` | Three parameters `T, R, R_X` |
| `Joiner` type | Two type parameters | Three parameters, declaring the exception type from `join()` |
| Subtask failure with built-in Joiner | `FailedException` | `ExecutionException` |
| Timeout error | `TimeoutException` in preview API | `CancelledByTimeoutException` as cause |
| Custom Joiner timeout callback | `onTimeout()` | `timeout()` |
| Opening a scope with customized default config | Pass Joiner and config operator | Added `open(configOperator)` using the default policy |
| Result type of `allSuccessfulOrThrow()` | Returns a list of results | Still returns `List<T>` in fork order |

Java 26 code may not compile on Java 27 due to changes in type parameters, exceptions, and callbacks. When upgrading a preview feature, re-read the Javadoc for the target JDK and update source code to the new API. Do not keep names like `FailedException`, `TimeoutException`, or `onTimeout()` in Java 27 examples.

## 13. Running Previews in CI and Development Environments

Compile and run must use the same preview release:

```bash
javac --enable-preview --release 27 -Xlint:preview -d out CheckoutPreview.java
java --enable-preview -cp out CheckoutPreview
```

With Maven or Gradle, configure compiler release 27 and enable preview for compile, test, and runtime forks. Do not enable preview only for the compiler and forget the JVM running tests. Pin the JDK 27 vendor/build in the toolchain and record `java -version` in CI logs.

Preview does not require `--add-modules` for this example because the API resides in `java.base`. Do not add an incubator module merely because the API is unstable; preview and incubator are two distinct statuses.

When deploying to production:

- Enable previews only if you accept the risk of API changes.
- Do not publish public libraries depending on preview APIs as if they were stable contracts.
- Isolate experimental code from modules requiring long-term compatibility.
- Retest when updating the JDK or moving to the next preview round.
- Plan a replacement with stable APIs if the preview changes or is withdrawn.

## 14. When Should You Use StructuredTaskScope?

**Suitable when:**

- A parent request calls multiple independent services and aggregates results.
- Child tasks must finish before the parent request completes.
- Remaining tasks must be cancelled when one task fails or the deadline expires.
- You need thread-group observability along scope relationships.
- Tasks are mostly I/O-bound and responsive to interrupts.

**Consider alternatives when:**

- Work is a background job that must continue after the parent request finishes.
- Tasks have no parent-child relationship or have independent lifecycles.
- You need queues, retries, rate limiting, or long-term scheduling.
- Dependencies lack reliable timeout/cancellation mechanisms.
- The product cannot enable preview features.

For JDK 26 or runtimes without preview enabled, use stable APIs such as `ExecutorService`, virtual-thread-per-task executors, and `Future`/`invokeAll` with timeouts, or `CompletableFuture` with appropriate timeout policies. Those options remain supported, though the application must manage task cancellation, waiting, and lifecycle linking more carefully itself. Do not use JDK 27 preview APIs in artifacts that must run on JDK 26.

## 15. Extending the Lab

After running the example, try these modifications:

1. **Reduce timeout:** change two seconds to 100 ms and observe which tasks are interrupted.
2. **Trigger a service error:** make `fetchCart()` throw `IOException`; verify `join()` throws `ExecutionException` with `IOException` as its cause.
3. **Switch Joiner:** use `Joiner.allSuccessfulOrThrow()` with three tasks returning the same type `String`, then check that list order matches fork order.
4. **Use alternative sources:** call two replicas with `anySuccessfulOrThrow()`; observe the other replica being cancelled once the first result arrives.
5. **Name the scope:** change the scope name and inspect it in JDK 27 thread dumps/JFR.
6. **Test interruption:** interrupt the owner thread while it is joining; verify cleanup completes and interrupt status is restored.
7. **Test an uncooperative task:** temporarily simulate a subtask that ignores interrupts; observe why `close()` can wait a long time. Do not run this scenario in production.

For each experiment, record the JDK build, timeout, subtask count, completion time, exceptions, and time from cancellation until the scope finishes closing.

## 16. Completion Checklist

- [ ] Confirmed use of JDK 27 and the exact target build.
- [ ] Enabled preview for both compilation and execution.
- [ ] Distinguished preview APIs from incubator modules.
- [ ] Opened the scope inside try-with-resources.
- [ ] Forked independent tasks before joining.
- [ ] Configured scope name and timeout.
- [ ] Understood that the timeout starts immediately when the scope opens.
- [ ] Retrieved results after joining without calling `Subtask.get()` beforehand.
- [ ] Distinguished subtask errors from `CancelledByTimeoutException`.
- [ ] Ensured tasks respond to interrupts.
- [ ] Configured timeouts for HTTP/database clients at the dependency layer.
- [ ] Verified that `close()` waits for all subtasks to terminate.
- [ ] Checked API changes from the Java 26 preview to the Java 27 preview.
- [ ] Recorded JDK build and run outputs for reproducibility.

## References

1. [Oracle Java SE 27 API – StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
2. [Oracle Java SE 27 API – StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
3. [Oracle Java SE 27 – Structured Concurrency Developer Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
4. [JEP 533 – Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
5. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
6. [Oracle Consolidated JDK 27 Release Notes – JDK 27.0.1.1](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
7. [Oracle Java SE 26 API – StructuredTaskScope (Sixth Preview, for change comparison)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
