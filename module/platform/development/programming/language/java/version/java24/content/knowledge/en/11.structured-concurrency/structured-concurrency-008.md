# Comparing the Scope Model with `ExecutorService` and `CompletableFuture`

## 1. Objectives and Feature Status as of November 2026

In the **Structured Concurrency** chapter of the `JAVA_VERSION_JAVA24` module, this lesson helps you choose how to organize concurrent tasks when handling a request: **`StructuredTaskScope`**, **`ExecutorService` + `Future`**, or **`CompletableFuture`**.

After this lesson, you will be able to:

1. Explain the **parent–child** lifecycle boundary of structured concurrency, the meaning of `fork`, `join`, `close`, and task cancellation on error.
2. Implement the same fan-out/fan-in task using all three models, understanding differences in results, errors, and resource cleanup.
3. Distinguish the **all must succeed** policy from **first successful result**; avoid confusing `CompletableFuture.anyOf` with `ShutdownOnSuccess`.
4. Choose the right model for independent tasks, asynchronous pipelines, long-lived services, or tasks tightly bound to a single request.
5. Know that **the Structured Concurrency API in JDK 24 is preview**, recognize incompatible changes from Java 25 to Java 27, and keep applications safe when upgrading.

> **Current Status (29/11/2026):** Java 24 provides **JEP 499 — Structured Concurrency (Fourth Preview)** with the `java.util.concurrent.StructuredTaskScope<T>` class and `ShutdownOnFailure` / `ShutdownOnSuccess` policies. Java 25 made major API changes in **JEP 505 (Fifth Preview)**, Java 26 continued with **JEP 525 (Sixth Preview)**, and Java 27 currently has **JEP 533 (Seventh Preview)**. **Structured Concurrency has still not been standardized in JDK 27**. The JDK 24-specific examples below require `--enable-preview`; Java 27 syntax is shown separately so an already-replaced preview API is not used accidentally. Virtual threads and `ExecutorService`/`CompletableFuture` are standardized mechanisms; **Structured Concurrency is not yet a stable API across JDKs**.

For new projects, prefer an LTS JDK still supported by your vendor (e.g., JDK 25 LTS) and choose preview APIs only if the team is ready to compile, test, and upgrade per release. JDK 24 is a non-LTS branch past its regular update cycle. The principles of lifecycle, error, and cancellation management remain valuable in modern Java even without using preview APIs.

## 2. Three Ways to Structure the Same Request

Suppose an endpoint needs to concurrently:

- Fetch user details from service A.
- Fetch order count from service B.
- Combine both values into a `Profile`, succeeding only if **both results** are valid.

Diagram:

```text
Request
  |
  +---- fetchUser() ---------+
  |                         +---- Profile(user, orders)
  +---- fetchOrderCount() ---+
  |
  +---- Return response, after handling errors and lifecycle of both tasks
```

All three approaches can run identically in parallel when configured comparably, yet their **lifecycle and error guarantees** differ.

| Aspect | JDK 24 `StructuredTaskScope` preview | `ExecutorService` + `Future` | `CompletableFuture` |
|---|---|---|---|
| Primary goal | Group child work **with the request lifecycle** as one unit | Manage execution venue, submit tasks, and obtain `Future`s | Describe an **asynchronous dependency graph** and transformation steps |
| Starting tasks | `scope.fork(Callable)` | `executor.submit(Callable)` | `supplyAsync(Supplier, executor)` or other factories |
| Waiting and combining | `scope.join()`, `ShutdownOnFailure`/`ShutdownOnSuccess` policies | `Future.get()`, `invokeAll`, `invokeAny` | `thenCombine`, `allOf`, `anyOf`, `join()` |
| Lifecycle | Scope tied to a `try` block; `close()` waits for subtasks to finish | Executor can use `try`-with-resources or be long-lived | `CompletableFuture` itself does not own/bound an executor's lifecycle |
| When a subtask fails | `ShutdownOnFailure` policy **proactively shuts down** remaining tasks | Each `Future` holds its error; custom fail-fast requires explicit coordination/cancellation, or `invokeAny`/similar mechanisms | `thenCombine`/`allOf` propagate errors per completion stage; **do not automatically guarantee cancelling sibling work** |
| When a subtask succeeds | `ShutdownOnSuccess` can pick the **first success** and shut down the rest | `invokeAny` supports first successful result and cancels other tasks | `anyOf` takes the **first completion**, including failures; *first success* requires extra logic |
| Execution threads | Creates **a virtual thread per subtask** in the scope by default | Determined by executor: pool, scheduled, virtual thread per task, etc. | Uses `ForkJoinPool.commonPool()` by default for async without an executor; custom executor can be passed |
| Timeouts | JDK 24 has `joinUntil(Instant)` | `Future.get(timeout)`, `invokeAll(timeout, ...)`, etc. | `orTimeout`, `completeOnTimeout`, and external deadline configuration |
| API stability | **Preview**, changed substantially between JDK 24–27 | **Standard** | **Standard** |
| Observability tools | Parent–child relationship appears in thread dumps/JFR; scope is a logical unit | By executor, task, thread, and diagnostic tools | By completion stages, executor, custom tracing/correlation |

You cannot conclude that a scope is **always faster** than an executor or `CompletableFuture`: they can use **the same virtual threads** and the same downstream I/O. The central benefit of a scope is **structured management of work, failures, and lifecycle**; throughput depends on connection limits, CPU, I/O, timeouts, and workload.

## 3. Why Is It Called Structured Concurrency?

In sequential code, calling a method and returning makes the operation's lifetime scope obvious. When creating tasks with an executor or futures without clear boundaries, a task can keep running after the request has given up, making errors hard to attribute back to the right request.

Structured concurrency gathers related subtasks inside a **scope**:

```text
Owner thread (handles request)
|
+-- open StructuredTaskScope
|    |
|    +-- subtask A: fetchUser
|    +-- subtask B: fetchOrderCount
|    |
|    +-- join: wait or apply early-termination policy
|
+-- close: shut down if needed, wait for remaining subtasks to actually finish
|
+-- continue processing outside scope
```

Core points:

1. **Owner** is the thread opening the scope. Certain operations like `join()` and `close()` must be called by the owner; a scope is not a global executor freely shared across arbitrary threads.
2. **Fork** starts a subtask and returns `Subtask<T>` — a handle to the result, state, or exception.
3. **Join** waits according to **the scope's policy**. With `ShutdownOnFailure`, a failure may shut down the scope and wake `join` early; that **does not mean all other tasks stopped instantaneously**.
4. **Close** is the lifecycle boundary: it requests remaining unfinished tasks to stop and **waits for them to terminate**. Thus subtasks cannot continue running *past* a successfully closed scope.
5. **Interrupt is only a cooperative request**, not a kill. If a task ignores interrupts or gets stuck in an uninterruptible operation, `close()` can be delayed for a very long time. Set I/O timeouts and design cancellable tasks.

In JDK 24, scopes use subclasses to define policies; from JDK 25 onward, the design moved to `open(...)` factories and `Joiner`s. **The structural concept remains intact**, while **specific source code is incompatible** across preview versions.

## 4. Hands-On Example on JDK 24: All Three Models

Create **`CompareConcurrency24.java`** below. The example simulates I/O using `Thread.sleep` only; no external server or library is needed. All three approaches use the same `fetchUser()` and `fetchOrderCount()` methods, so the difference lies in **orchestration**, not business logic.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.StructuredTaskScope;

public class CompareConcurrency24 {

    record Profile(String user, int orders) {}

    static String fetchUser() throws InterruptedException {
        Thread.sleep(180);
        return "An";
    }

    static int fetchOrderCount() throws InterruptedException {
        Thread.sleep(120);
        if (Boolean.getBoolean("demo.failOrders")) {
            throw new IllegalStateException("Order service failed");
        }
        return 3;
    }

    // JDK 24: JEP 499, fourth preview.
    static Profile withScope() throws InterruptedException, ExecutionException {
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            var user = scope.fork(CompareConcurrency24::fetchUser);
            var orders = scope.fork(CompareConcurrency24::fetchOrderCount);

            scope.join().throwIfFailed();
            return new Profile(user.get(), orders.get());
        }
    }

    // Standard API: executor manages workers, Future holds results.
    static Profile withExecutor() throws InterruptedException, ExecutionException {
        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> user = executor.submit(CompareConcurrency24::fetchUser);
            Future<Integer> orders =
                    executor.submit(CompareConcurrency24::fetchOrderCount);

            try {
                return new Profile(user.get(), orders.get());
            } catch (InterruptedException | ExecutionException ex) {
                user.cancel(true);
                orders.cancel(true);
                throw ex;
            }
        }
    }

    // Adapter for Supplier because CompletableFuture.supplyAsync
    // does not accept a lambda declaring throws InterruptedException.
    static String fetchUserUnchecked() {
        try {
            return fetchUser();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    static int fetchOrderCountUnchecked() {
        try {
            return fetchOrderCount();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    // Standard API: async composition between two completion stages.
    static Profile withCompletableFuture() {
        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            CompletableFuture<String> user =
                    CompletableFuture.supplyAsync(
                            CompareConcurrency24::fetchUserUnchecked, executor);
            CompletableFuture<Integer> orders =
                    CompletableFuture.supplyAsync(
                            CompareConcurrency24::fetchOrderCountUnchecked, executor);

            try {
                return user.thenCombine(orders, Profile::new).join();
            } catch (CompletionException ex) {
                user.cancel(true);
                orders.cancel(true);
                throw ex;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "scope" : args[0];
        Profile profile = switch (mode) {
            case "scope" -> withScope();
            case "executor" -> withExecutor();
            case "future" -> withCompletableFuture();
            default -> throw new IllegalArgumentException("Unknown mode: " + mode);
        };
        System.out.println(profile);
    }
}
```

Compile with **JDK 24 itself** and enable preview (required because the file contains `StructuredTaskScope`):

```bash
java --version
javac --version

javac --enable-preview --release 24 CompareConcurrency24.java

java --enable-preview CompareConcurrency24 scope
java --enable-preview CompareConcurrency24 executor
java --enable-preview CompareConcurrency24 future
```

On success, each mode prints:

```text
Profile[user=An, orders=3]
```

You can simulate a service failure:

```bash
java --enable-preview -Ddemo.failOrders=true CompareConcurrency24 scope
java --enable-preview -Ddemo.failOrders=true CompareConcurrency24 executor
java --enable-preview -Ddemo.failOrders=true CompareConcurrency24 future
```

In the failure scenario, **do not expect the program to print `Profile`**. `scope` reports `ExecutionException` via `throwIfFailed()`; `executor` reports `ExecutionException` when calling `Future.get()` on the failing subtask; `CompletableFuture.join()` reports `CompletionException`. All three examples let the exception propagate out of `main`, so the JVM may print a stack trace and exit with a non-zero code. Exact completion times and which task logs first are nondeterministic.

**Explanation of key code differences:**

- **Scope:** `ShutdownOnFailure` shuts down when a subtask fails without the author manually checking `get()` order. `scope.join().throwIfFailed()` ensures `user.get()` and `orders.get()` are read only after confirming both tasks succeeded. `close()` also waits for cancelled tasks to finish.
- **Executor:** `user.get()` may be waiting on A's result while B has already failed. B's exception is only noticed when execution reaches `orders.get()`. You can use `ExecutorCompletionService`/`invokeAll`/`invokeAny` or custom coordination depending on your goal. `cancel(true)` requests subtask interruption; `ExecutorService.close()` still waits for the executor to terminate.
- **CompletableFuture:** `thenCombine` computes `Profile` only after **both stages** complete normally; a failure causes the combined stage to fail, without inherently creating a parent–child relationship or synchronized cancellation between the two tasks. `CompletableFuture`'s `cancel(true)` represents **exceptional completion** and does not guarantee interrupting the thread executing the supplier; the executor's `close()` is what bounds the lifecycle of running tasks in this example.

> **Fairness in comparison:** In this example, both `withExecutor` and `withCompletableFuture` use `Executors.newVirtualThreadPerTaskExecutor()` — a standard API. JDK 24's `StructuredTaskScope.ShutdownOnFailure` also creates virtual threads by default. Therefore, observed differences are primarily in **cancellation/error policy**; you cannot use this example to claim one model is inherently faster.

## 5. Two Common Scope Policies in Java 24

### 5.1. All Must Succeed: `ShutdownOnFailure`

For a customer profile needing data from two backends, **both subtasks** must succeed. The right policy is `ShutdownOnFailure`:

```java
try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
    var user = scope.fork(() -> fetchUser());
    var orders = scope.fork(() -> fetchOrderCount());

    scope.join().throwIfFailed();

    // Process only after passing the failure check:
    return new Profile(user.get(), orders.get());
}
```

This snippet reuses the methods and record from `CompareConcurrency24`. The policy class's `join()` can return when a task fails; `throwIfFailed()` surfaces the error to the owner. If one task fails while its sibling is still running, the scope **sends an interrupt**, and `close()` waits for the task to actually terminate. Design `Callable`s to honor interrupts, apply timeouts on sockets/HTTP/databases, and avoid swallowing `InterruptedException`.

### 5.2. Getting the First Successful Result: `ShutdownOnSuccess`

Suppose you send the same independent lookup to two interchangeable data sources. You need the **first successful result**:

```java
static String firstSuccessfulAnswer() throws InterruptedException, ExecutionException {
    try (var scope = new StructuredTaskScope.ShutdownOnSuccess<String>()) {
        scope.fork(() -> {
            Thread.sleep(200);
            return "provider-A";
        });

        scope.fork(() -> {
            Thread.sleep(60);
            return "provider-B";
        });

        scope.join();
        return scope.result();
    }
}
```

In this simulated example, `provider-B` is likely to win due to the shorter sleep, yet **winning order must not be treated as a JVM guarantee**. `ShutdownOnSuccess` waits for one task to **succeed**, then shuts down the remaining task; if all tasks fail, `scope.result()` throws `ExecutionException`.

Contrast this with:

```java
CompletableFuture<Object> firstCompletion =
        CompletableFuture.anyOf(futureA, futureB);
```

`anyOf` completes with **the first stage to finish**, including **failures**; if A fails early while B could succeed later, `anyOf` can fail outright. If the business logic wants **first success**, use an appropriate policy such as JDK 24's `ShutdownOnSuccess`, JDK 27's `Joiner.anySuccessfulOrThrow()`, or build equivalent logic in `CompletableFuture`. `ExecutorService.invokeAny(...)` is also a standard API supporting **one successful result** and requesting cancellation of remaining tasks, so preview features are not needed for every race scenario.

## 6. Lifecycle and Cancellation: Easily Misunderstood Guarantees

| Event | Java 24 Scope | Executor/Future | CompletableFuture |
|---|---|---|---|
| Subtask failure | `ShutdownOnFailure` policy shuts down scope; owner checks via `throwIfFailed()` | `get()` on failed Future throws `ExecutionException`; other Futures are not automatically cancelled | Dependent stages complete exceptionally per composition rules; siblings are not automatically cancelled |
| Owner interrupted while waiting | `join()` throws `InterruptedException`; `close()` still requests cancellation and waits for subtasks | `Future.get()` throws `InterruptedException`; must clean up Futures/executor properly | `join()` does not throw checked `InterruptedException`; `get()` does; requires explicit interrupt rules |
| Subtask ignores interrupt | Scope can be **slow to close** because `close()` must wait | Executor `close()` can also be **slow to close** | `CompletionStage` does not guarantee stopping suppliers; an owned executor can be slow to close |
| Need to stop a workflow | Scope shutdown/cancel + wait for completion | Per-task `Future.cancel(true)`, `shutdownNow`, or `invokeAny` and custom policy | `cancel`/`orTimeout` changes future state; actively manage computation/task sources |
| Spawning new child work | Bound to open scope, with owner and join boundary | Can submit whenever executor is accepting work | Can create independent stages/tasks; more dispersed lifecycle |

**Do not equate "cancelling a Future" with "interrupting a Java thread"**. `FutureTask.cancel(true)` on an executor-managed task **attempts to interrupt** the running task; whereas per `CompletableFuture`'s documentation, the `mayInterruptIfRunning` parameter has no effect in that implementation. Network/native tasks ignoring interrupts can keep running until their natural timeout.

**Do not equate "`join` returned" with "all threads are dead"**. With `ShutdownOnFailure`/`ShutdownOnSuccess`, the policy can wake the owner as soon as an error/success occurs. Before leaving `try`, `close()` waits for remaining subtasks to actually finish, so a request cannot "abandon" child tasks in the scope.

## 7. Deadlines and Timeouts for a Request

### On JDK 24: Scope's `joinUntil(Instant)`

```java
import java.time.Instant;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeoutException;

static String requestWithDeadline() throws Exception {
    Instant deadline = Instant.now().plusSeconds(2);

    try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
        var one = scope.fork(() -> {
            Thread.sleep(100);
            return "A";
        });
        var two = scope.fork(() -> {
            Thread.sleep(200);
            return "B";
        });

        scope.joinUntil(deadline).throwIfFailed();
        return one.get() + two.get();
    } catch (TimeoutException timeout) {
        // try-with-resources will close the scope, requesting cancellation of running tasks
        throw new IllegalStateException("Request timed out", timeout);
    }
}
```

This is an illustrative snippet **to place inside a class** and requires JDK 24 preview to compile. The deadline is an **absolute timestamp**; `Instant.now().plusSeconds(2)` is only for simulation. In real services, deadlines usually come from the request, client, or business SLA. Remember `close()` can take extra time waiting on tasks that ignore interrupts; **the deadline does not guarantee a hard total wall-clock cap during cleanup**.

### On `ExecutorService` and `CompletableFuture`

- `Future.get(2, TimeUnit.SECONDS)` sets a timeout on **the wait**; on expiration, it throws `TimeoutException`, yet computation may continue until you explicitly cancel it.
- `ExecutorService.invokeAll(tasks, timeout, unit)` runs multiple tasks and cancels incomplete ones when time expires; well suited for homogeneous fan-out.
- `CompletableFuture.orTimeout(2, SECONDS)` completes the future with `TimeoutException`, without automatically stopping a supplier doing I/O.
- Regardless of model, configure timeouts on **HTTP clients, JDBC/network layers**, control retries, and ensure idempotency when requests are cancelled.

## 8. When to Choose Scope, `ExecutorService`, or `CompletableFuture`?

### Choose Scope When Tasks Share a Single Lifecycle

Consider `StructuredTaskScope` when a request **must** coordinate related subtasks, needs a *fail-fast* or *first-success* policy, requires clear error/cancellation propagation, and benefits from seeing parent–child structure in thread dumps.

Examples: an HTTP handler fetching profile data, a payment flow needing parallel reconciliation across independent sources, or an aggregation task whose parts must finish before returning. Because the API remains preview in JDK 27, production projects must explicitly accept version constraints, source-stability risks, and periodic upgrade requirements.

### Choose `ExecutorService` for Stable Execution Orchestration and Separate Ownership

`ExecutorService` is a standard API suitable for managing where work runs, bounded worker pools, scheduling, or **multiple requests sharing one executor**. `Executors.newVirtualThreadPerTaskExecutor()` is also a standard API when the workload is blocking I/O with high concurrency.

For homogeneous task batches, look at `invokeAll`/`invokeAny` before writing multiple `Future.get()` calls manually. If an executor has an **application-wide** lifecycle, do not close it after each request; place ownership at the right layer and ensure requests cancel unneeded `Future`s. When concurrency caps are required, use an appropriate pool, `Semaphore`, connection pool, or rate limiter — virtual threads do not automatically throttle downstream load.

### Choose `CompletableFuture` When You Need Async DAGs and Callback Composition

Example:

```java
CompletableFuture<String> user = fetchUserAsync();
CompletableFuture<Integer> orders = fetchOrdersAsync();

CompletableFuture<Profile> profile =
        user.thenCombine(orders, Profile::new)
            .thenApply(p -> new Profile(p.user().trim(), p.orders()));
```

This is an **API sketch**: `fetchUserAsync()` and `fetchOrdersAsync()` are application methods returning `CompletableFuture` that must be defined/configured with an appropriate executor for the real system. If step B depends on A's result, use `thenCompose`; if two branches are independent and need combining, use `thenCombine`; to catch errors in a stage, use `exceptionally`/`handle`/`whenComplete` as appropriate.

`CompletableFuture` fits well when libraries already return `CompletionStage`, requiring multi-branch callbacks or integration with asynchronous systems. However, you must explicitly decide how to cancel branches, manage executors, set timeouts, propagate logging/correlation context, and avoid losing request stack traces.

### Quick Selection Matrix

| Need | Recommended Choice |
|---|---|
| One request with 2–10 subtasks, needing all results or fail-fast | Scope if preview is accepted; if a stable API is needed: `ExecutorService` with explicit error/cancellation policy |
| Running thousands of independent I/O tasks, managing executor and downstream limits | `ExecutorService` or virtual-thread-managed framework; add concurrency/rate limits |
| Asynchronous network steps returning `CompletionStage` with rich dependencies | `CompletableFuture` |
| Needing only the first successful result from multiple sources | `ExecutorService.invokeAny`; or scope with *first success* policy |
| Taking the **first result to complete regardless of success/failure** | `CompletableFuture.anyOf` when business semantics match |
| Periodic tasks running for the application's entire lifetime | `ScheduledExecutorService` or dedicated scheduler |
| Need older JDK baseline support or commitment to avoid previews | `ExecutorService`/`CompletableFuture` plus virtual threads if the baseline supports them |

## 9. Upgrading Properly from Java 24 to Current JDKs

**This is the most error-prone spot when copying preview code.** Java 24 uses **concrete classes and subclasses**, whereas Java 25+ uses **interfaces, factories, and Joiners**. Java 27 further changed error signatures and generic types.

| Version | JEP | Status | API Signature Clues |
|---|---|---|---|
| Java 21 | JEP 453 | First Preview | Initial `StructuredTaskScope` |
| Java 22 | JEP 462 | Second Preview | Preview continued |
| Java 23 | JEP 480 | Third Preview | Preview continued |
| **Java 24** | **JEP 499** | **Fourth Preview** | `new StructuredTaskScope.ShutdownOnFailure()`, `.join().throwIfFailed()`; `ShutdownOnSuccess.result()` |
| Java 25 | JEP 505 | Fifth Preview | **Redesigned**: `StructuredTaskScope.open(...)`, `Joiner` replacing old policy subclasses |
| Java 26 | JEP 525 | Sixth Preview | Further adjustments to `Joiner`/configuration/timeout API |
| **Java 27** | **JEP 533** | **Seventh Preview** | Preview continued; policy-driven `join()` can throw **checked `ExecutionException`** and signature supports Joiner exception types |

Do not take Java 24 code with `new StructuredTaskScope.ShutdownOnFailure()` and merely change `--release 24` to `--release 27`: **the old subclasses/policies are no longer the corresponding API**. Also do not take Java 25/26 snippets and assume **`join()`'s exception types** remain unchanged in Java 27.

### Same "Both Succeed" Operation on Java 27 — Separate Example

Save the following as **`Scope27Example.java`** and compile **on JDK 27**, not with JDK 24:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class Scope27Example {
    record Profile(String user, int orders) {}

    static String fetchUser() throws InterruptedException {
        Thread.sleep(100);
        return "An";
    }

    static Integer fetchOrderCount() throws InterruptedException {
        Thread.sleep(120);
        return 3;
    }

    static Profile loadProfile() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            Subtask<String> user = scope.fork(Scope27Example::fetchUser);
            Subtask<Integer> orders =
                    scope.fork(Scope27Example::fetchOrderCount);

            // Default policy: all succeed; on failure, throw exception.
            scope.join();
            return new Profile(user.get(), orders.get());
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadProfile());
    }
}
```

Compile/run on **JDK 27**:

```bash
javac --enable-preview --release 27 Scope27Example.java
java --enable-preview Scope27Example
```

The default policy of `StructuredTaskScope.open()` in JDK 27 waits for all subtasks to succeed; if one fails, the scope cancels unfinished work and `join()` throws `ExecutionException`. For first-successful-result in Java 27, use `StructuredTaskScope.open(StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())`; `scope.join()` returns a `String` or throws `ExecutionException` if no subtask succeeds.

On JDK 27, `Joiner` has generic form `Joiner<T,R,R_X extends Throwable>`; `StructuredTaskScope` also has three corresponding type parameters. **JDK 24 does not have this factory/Joiner pattern.** Check the API docs of **the target JDK** and recompile. Do not pass `javac --enable-preview --release 24` to a JDK 27 compiler to emulate JDK 24's preview: previews are enabled only for the running compiler's version.

## 10. Limitations, Observability, and Testing

### Proactively Check What Scopes Do Not Solve

- **Concurrency limits:** `fork` creates a virtual thread per subtask by default without adding a concurrency cap or rate limit. Use `Semaphore`, HTTP client connection limits, an appropriate bounded executor, or business policies.
- **Cancellation correctness:** cancelling typically sends an interrupt; if a subtask already wrote to a DB or called a payment API, cancellation does not automatically undo side effects. Use transactions, idempotency keys, or compensating designs.
- **Context propagation:** scoped values support scope-bound context models in modern JDKs, though you must verify status and rules per release; avoid assuming every `ThreadLocal` automatically propagates into subtasks.
- **Completion order:** two tasks running concurrently can finish in any order. `Future.get()` order in source code does not dictate completion order; fail-fast likewise does not guarantee error order when multiple tasks fail nearly simultaneously.
- **Error model:** do not attempt to call `Subtask.get()` when a task has not completed successfully. With the Java 24 API, the owner must call `join()`/`joinUntil()` before reading results; otherwise `IllegalStateException` may be thrown.
- **Observability:** scopes surface task hierarchy trees in JSON thread dumps. `CompletableFuture` and executors can still be observed via JFR/traces/logs, though request business relationships need explicit correlation IDs.

### Meaningful Test Suggestions

1. **Happy path:** both A and B succeed; `Profile` result is accurate across all three models.
2. **One task fails early:** enable `-Ddemo.failOrders=true` and observe exception/cancellation scope without assuming every model fails at the exact same instant.
3. **One very slow task:** make task 1 wait long and task 2 fail; measure time until the owner gets the error, `close()` duration, and interrupt responsiveness.
4. **Owner interrupted:** run the request on a cancellable thread; verify cleanup, `InterruptedException`, and proper restoration of interrupt status.
5. **Timeouts and side effects:** test deadlines, JDBC/HTTP timeouts, retries/idempotency, open connection counts, and still-pending tasks when a request is cancelled.
6. **Many concurrent requests:** measure throughput, p95/p99 latency, memory, CPU, connection pools, and active task counts. Compare using the same executor/virtual-thread strategy so model differences are not confused with configuration differences.

On supporting JDKs, you can capture a JSON thread dump while the application runs:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

In the file, scopes can appear as parent–child groupings; display names and details vary by JDK. JFR provides additional events for virtual threads, waiting operations, and resources. Avoid inferring from a single thread dump snapshot that no task leaks or timeouts exist: observe the full lifecycle and realistic load.

### Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Java 24 reports `preview features are disabled` | Preview not enabled for `StructuredTaskScope` | Use `javac --enable-preview --release 24` and `java --enable-preview` |
| `ShutdownOnFailure` does not exist on Java 25+ | Preview API was redesigned | Use `StructuredTaskScope.open(...)`/`Joiner` per target release API |
| `scope.join()` has different exception types after upgrading to Java 27 | JEP 533 changed generic exception types on Joiner | Check updated signatures and handle `ExecutionException` for corresponding policies |
| First `Future.get()` waits long even though second Future already failed | `get()` waits in call order rather than picking completed tasks | Use `ExecutorCompletionService`, `invokeAll`/`invokeAny`, or a fail-fast scope |
| `CompletableFuture.anyOf` reports an error even though another task could succeed | `anyOf` follows **first completion**, including failures | Use `invokeAny` or a first-success policy |
| `CompletableFuture.cancel(true)` leaves I/O running | `CompletableFuture` cancellation does not guarantee interrupting the supplier | Configure timeouts/cancellation at the task and real executor layers |
| Scope cancelled yet `close()` still waits long | Subtask ignores interrupt or I/O has no timeout | Fix task to cooperate with cancellation, add I/O timeouts, avoid deadlocks |
| Opened scope and forked without calling `join()` | Violates structured usage rules | Owner must join before reading results and leaving scope |
| Many virtual threads overload backend | Concurrency exceeds downstream limits | Use semaphores, connection pools, rate limits, and task caps |

## 11. Exercises and Checklist

**Exercises:**

1. Run all three modes of `CompareConcurrency24` and measure timings. Why do small differences across a few runs not prove which model is better?
2. Add the `demo.failOrders` flag to simulate an error. Compare `ExecutionException` with `CompletionException` and when the remaining task receives a cancellation request.
3. Put `Thread.sleep(5000)` in `fetchUser` and fail immediately in `fetchOrderCount`. Why can a fail-fast scope report the error earlier than sequential `Future.get()` calls?
4. Write a `race` branch using `ShutdownOnSuccess<String>` and `ExecutorService.invokeAny`; explain why `CompletableFuture.anyOf` is not equivalent.
5. Set a deadline via `joinUntil(Instant.now().plusSeconds(1))` on the JDK 24 scope; compare with `Future.get(1, SECONDS)` and `CompletableFuture.orTimeout(1, SECONDS)`.
6. Test a task that intentionally ignores interrupts; why can the scope closing rule make the program wait for a very long time?
7. On **JDK 27**, run `Scope27Example` and compare against the Java 24 version. Which syntax/APIs changed? Why must it be recompiled?

**Checklist:**

- [ ] Distinguish the lifecycles of scopes, executors, and completion stages.
- [ ] Know that `StructuredTaskScope` in **Java 24 is fourth preview**, not a standard API.
- [ ] Understand `fork`/`join`/`close`, owner, `Subtask`, and interrupt cooperation.
- [ ] Distinguish fail-fast, all-success, first-success, and first-completion.
- [ ] Choose `ExecutorService.invokeAll`/`invokeAny` and `CompletableFuture.thenCombine`/`thenCompose` for the right purposes.
- [ ] Know that `CompletableFuture.cancel(true)` does not guarantee interrupting the task.
- [ ] Do not use Java 24's `ShutdownOnFailure` as the current Java 27 API.
- [ ] Know that from Java 25 the API moved to factories/Joiners, and Java 27 remains in **seventh preview**.
- [ ] Verify timeouts, cancellation, concurrency limits, and exceptions with real tests.

## Official References

1. [Oracle Java 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html) — `StructuredTaskScope`, `ShutdownOnFailure`, and `ShutdownOnSuccess` in the Java 24 preview.
2. [Oracle Java 24 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — `fork`/`join`/`close`, scope owner, cancellation, and policies.
3. [Oracle Java 24 — ShutdownOnFailure](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html) — fail-fast, `throwIfFailed()`, `joinUntil()`.
4. [Oracle Java 24 — ShutdownOnSuccess](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnSuccess.html) — first-success and `result()`.
5. [Oracle Java 24 — Subtask](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html) — state/result/exception.
6. [Oracle Java 24 — ExecutorService](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/ExecutorService.html) — executor lifecycle, `Future`, `invokeAll`/`invokeAny`.
7. [Oracle Java 24 — CompletableFuture](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — composition, default executor, and `cancel` semantics.
8. [OpenJDK — JEP 499](https://openjdk.org/jeps/499) — Java 24's Structured Concurrency (Fourth Preview).
9. [OpenJDK — JEP 505](https://openjdk.org/jeps/505) — Fifth Preview, API redesign in Java 25.
10. [OpenJDK — JEP 525](https://openjdk.org/jeps/525) — Java 26 Sixth Preview.
11. [OpenJDK — JEP 533](https://openjdk.org/jeps/533) — Java 27 Seventh Preview.
12. [Oracle Java 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — current `open`, Joiner, timeout, and scope hierarchy.
13. [Oracle Java 27 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — Java 27 signatures and `join()`.
14. [Oracle Java 27 — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — all-success/any-success policies and exception types.
15. [Oracle Java 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — confirms the feature remains in seventh preview.
