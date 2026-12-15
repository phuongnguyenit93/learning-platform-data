# Handling Resources and Ensuring Child Tasks Finish When Closing the Scope

> **Chapter:** Structured Concurrency
>
> **Version:** Java 25, JEP 505 — Structured Concurrency (Fifth Preview). This article focuses on the lifecycle of `StructuredTaskScope`, the order of `fork`/`join`/`close`, task cancellation, error handling, and resource cleanup. The API remains preview in JDK 25; preview must be enabled when compiling and running.

## 1. Why Must Child Task Lifecycles Be Tied to the Scope?

A request often splits into multiple independent tasks: reading a profile, fetching orders, loading access permissions, or calling another service. If each task runs on a thread without a clear lifecycle relationship to the parent request, the following can occur:

- The request already returned an error or timed out, yet child tasks keep running.
- One task fails while remaining tasks continue holding sockets, files, or database connections.
- Code reads results before a task has completed.
- Exceptions get lost on another thread or only show up in logs.
- A child task outlives the data/context it is using.

**Structured concurrency** organizes related tasks into a single unit of work with a clear scope. `StructuredTaskScope` establishes a lexical boundary: child tasks are forked inside the scope, and the scope does not finish closing until child threads have terminated.

The goals of this hands-on lesson are to ensure:

1. The scope is always closed, even when parent code encounters an exception.
2. Child tasks are awaited or cancelled according to a clear outcome policy.
3. When the scope closes, no child threads remain running in the background.
4. Every task releases the resources it owns.
5. Timeouts and interruptions are delivered to child tasks in a handleable way.

## 2. API Status in Java 25

`StructuredTaskScope` is a **preview API** in Java 25 under JEP 505 (fifth preview). It is not a final API. It must be compiled and run using JDK 25 with preview enabled:

~~~bash
javac --release 25 --enable-preview -d out src/main/java/example/ReportService.java
java --enable-preview -cp out example.ReportService
~~~

If using Maven or Gradle, configure the compiler and test/runtime tasks to pass `--enable-preview`; every environment running the program must also use the corresponding JDK 25. JDK 25 preview bytecode is not bytecode that can be carried to another JDK to run without recompiling.

**Current applicability scope:** JDK 26 continued previewing Structured Concurrency under JEP 525 (sixth preview). Because preview APIs can change across releases, the examples and API signatures in this article target JDK 25. For instance, the `open(joiner, configFunction)` overload in JDK 25 takes `Function<Configuration, Configuration>`, whereas JDK 26 changed the configuration parameter to `UnaryOperator<Configuration>`. When upgrading the JDK, read the Javadoc for the exact version and recompile. Do not copy old examples from earlier previews.

### Older APIs Not Used in Java 25

Examples from earlier preview versions may use constructors or policy classes such as `new StructuredTaskScope.ShutdownOnFailure()` and `new StructuredTaskScope.ShutdownOnSuccess<>()`, along with `throwIfFailed()`. That model is no longer the Java 25 API in JEP 505. Java 25 uses the `StructuredTaskScope.open(...)` factories and `StructuredTaskScope.Joiner`.

## 3. Standard Lifecycle of a Scope

`StructuredTaskScope` is designed to be used with `try`-with-resources:

~~~text
Open scope
   |
   v
Fork subtasks
   |
   v
Join once to obtain outcome
   |
   v
Read results after join
   |
   v
Close scope automatically
   |
   v
Cancel remaining work (if any), wait for all child threads to finish
~~~

A scope has an **owner thread**, which is the thread that called `StructuredTaskScope.open()`. Only the owner may call `fork`, `join`, and `close`. Key rules:

- `fork` may be called multiple times before `join`.
- Do not call `fork` after `join`.
- `join` may only be called once.
- Only after `join` may the owner read results via `Subtask.get()` or `Subtask.exception()`.
- `close` is called automatically when exiting `try`-with-resources.
- If subtasks were forked and the block is exited before attempting `join`, `close` still closes the scope, cancels/waits for child tasks, and then throws `IllegalStateException`.

By default, `open()` creates unnamed virtual threads for each subtask, using a policy that waits for all subtasks to succeed or stops when one subtask fails. The default scope has no timeout.

## 4. Basic Example: Fetching Data Concurrently and Closing the Scope Properly

Suppose a dashboard page needs a user profile, recent orders, and alerts. Three independent calls can run concurrently:

~~~java
import java.util.concurrent.StructuredTaskScope;

record Dashboard(
        UserProfile profile,
        OrderSummary orders,
        AlertSummary alerts) {}

final class DashboardService {

    private final UserService userService;
    private final OrderService orderService;
    private final AlertService alertService;

    DashboardService(
            UserService userService,
            OrderService orderService,
            AlertService alertService) {
        this.userService = userService;
        this.orderService = orderService;
        this.alertService = alertService;
    }

    Dashboard load(String userId) throws InterruptedException {
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(() -> userService.fetch(userId));
            var orders = scope.fork(() -> orderService.fetchRecent(userId));
            var alerts = scope.fork(() -> alertService.fetch(userId));

            // Wait per default policy: all succeed or one task fails.
            scope.join();

            // Only read Subtasks after join completes.
            return new Dashboard(
                    profile.get(),
                    orders.get(),
                    alerts.get());
        }
    }
}
~~~

If all three succeed, `join()` completes normally and the owner reads the results. If a subtask fails, the default policy cancels the scope, interrupts incomplete subtasks, and `join()` throws `StructuredTaskScope.FailedException`.

When the method returns, `try`-with-resources invokes `close()`. As a result, threads executing subtasks cannot continue running after the scope finishes closing.

## 5. What Does close() Actually Do?

`close()` does more than merely mark the scope as closed. According to the Java 25 contract, it:

1. Cancels the scope if it is not already cancelled.
2. Prevents forking any further subtasks.
3. Interrupts threads running incomplete subtasks.
4. Waits for all child threads to finish.
5. Only afterward allows the owner to proceed out of the scope.

This provides an important guarantee: **no subtask belonging to the scope is still running after `close()` completes**.

### What If the Owner Is Interrupted During close?

If the owner is interrupted while `close()` is waiting for child threads, `close()` continues waiting until all child threads finish. Upon completion, the owner's interrupt status is restored. This mechanism prioritizes ensuring child threads do not outlive the scope's lifecycle.

### Close Cannot Force a Task to Stop Instantly

`interrupt` is a signal asking a task to cooperate and stop. If a subtask:

- Swallows `InterruptedException` and continues looping.
- Blocks in an API that does not respond to interruption.
- Waits on a native call or an I/O operation with no timeout.
- Runs an infinite CPU loop without checking interrupts.

then `close()` may have to wait a very long time, or even never finish. Therefore, it is the subtask code's responsibility to respond to interruption and release resources.

## 6. Writing Safely Cancellable Subtasks

Never treat an interrupt as an exception to ignore. For a long-running task, check for interruption at reasonable points:

~~~java
static SearchResult search(Index index, Query query)
        throws InterruptedException {
    var results = new ArrayList<Document>();

    for (var partition : index.partitions()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Search cancelled");
        }

        results.addAll(index.search(partition, query));
    }

    return new SearchResult(results);
}
~~~

If the called API throws `InterruptedException`, it is usually best to let the exception propagate upward so the subtask exits. If caught to clean up first, restore the interrupt status or rethrow:

~~~java
try {
    return blockingOperation();
} catch (InterruptedException e) {
    cleanupLocalState();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

Do not use `Thread.interrupted()` carelessly across multiple layers to check status: this method reads and clears the interrupt status. If you only need to inspect it, `isInterrupted()` preserves the status.

For CPU-bound tasks, place interruption checkpoints in loops or between batches. For network/database clients, configure connect/read/query timeouts and use cancellable APIs if supported by the library.

## 7. Releasing Resources Directly Inside Subtasks

The scope manages thread lifecycles; it does not automatically close every resource used by threads. Each subtask must close the resources it owns using `try`-with-resources:

~~~java
static ParsedDocument parse(Path path) throws IOException {
    try (var input = Files.newInputStream(path);
         var reader = new BufferedReader(
                 new InputStreamReader(input, StandardCharsets.UTF_8))) {
        return parseDocument(reader);
    }
}

static ParsedDocument parseInSubtask(Path path) throws IOException {
    // Resources are closed whether parsing succeeds or fails.
    return parse(path);
}
~~~

If the scope is cancelled while reading, use suitable I/O APIs and configure timeouts/cancellation conditions. `try`-with-resources inside a subtask still runs as the stack unwinds due to an exception, thereby closing streams, statements, or response bodies owned by that subtask.

### Resource Ownership Rules

| Resource | Where It Should Be Owned and Closed |
| --- | --- |
| File stream opened solely for one subtask | That subtask itself, inside `try`-with-resources. |
| HTTP response/body of a child request | The subtask calling the HTTP client, closing the body after reading. |
| Dedicated JDBC connection/statement/result set | The subtask or transaction boundary that owns them. |
| Resource shared across multiple subtasks | One clear owner; synchronize access and close only after the scope has joined/closed. |
| Parent request-level resource | Closed by the parent request after the scope completes. |

Do not return from a subtask a stream, cursor, or response body that still depends on resources already closed inside the subtask. If the owner needs data after `join`, the subtask should return materialized values or an object with clearly defined ownership.

## 8. Failing Fast When a Subtask Fails

`StructuredTaskScope.open()` uses the default policy `Joiner.awaitAllSuccessfulOrThrow()`. If one subtask fails, the joiner cancels the scope and `join()` throws `FailedException` with the exception from the failed subtask as the cause.

~~~java
try (var scope = StructuredTaskScope.open()) {
    var customer = scope.fork(() -> customerService.find(customerId));
    var account = scope.fork(() -> accountService.load(customerId));
    var risk = scope.fork(() -> riskService.evaluate(customerId));

    scope.join();

    return new CustomerView(
            customer.get(),
            account.get(),
            risk.get());
} catch (StructuredTaskScope.FailedException e) {
    Throwable cause = e.getCause();
    throw new CustomerLoadException("Cannot load customer view", cause);
}
~~~

If `riskService.evaluate` fails, subtasks still running receive an interrupt. By the time `close()` finishes, all child threads have terminated. The exception still propagates back to the owner for handling at an appropriate boundary.

Do not catch every exception inside a subtask and return `null` just to avoid `FailedException`. Only convert an error into a fallback when the fallback is part of the business contract—for example, recommendations may be missing while the dashboard remains valid.

## 9. Choosing a Completion Policy with Joiner

Java 25 uses `StructuredTaskScope.Joiner` to define when a scope completes and what `join()` returns:

| Joiner | When `join()` Completes | Result |
| --- | --- | --- |
| `awaitAllSuccessfulOrThrow()` | All succeed or one subtask fails | `null`; first failure cancels the scope and is thrown via `FailedException`. |
| `allSuccessfulOrThrow()` | All succeed or one subtask fails | Stream of successful `Subtasks` in fork order; failure cancels the scope. |
| `anySuccessfulResultOrThrow()` | First subtask succeeds or all fail | Value of the first successful subtask; if all fail, throws `FailedException`. |
| `awaitAll()` | All subtasks finish | Does not automatically cancel the scope or throw subtask errors; owner can inspect each `Subtask`. |

Example needing the first successful result:

~~~java
Product findFromReplicas(String productId)
        throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<Product>anySuccessfulResultOrThrow())) {

        scope.fork(() -> replicaA.find(productId));
        scope.fork(() -> replicaB.find(productId));
        scope.fork(() -> replicaC.find(productId));

        // Once one replica returns a successful result, remaining tasks are cancelled.
        return scope.join();
    }
}
~~~

Use `anySuccessfulResultOrThrow()` only when results share the same type and one successful result suffices. For tasks returning different types, use `awaitAllSuccessfulOrThrow()` and read each `Subtask.get()` after join.

### When You Need to Collect All Outcomes Including Failures

`awaitAll()` waits for all subtasks to finish without automatically cancelling on failure. After join, the owner can inspect `Subtask.state()` and `Subtask.exception()` to decide how to aggregate:

~~~java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<Result>awaitAll())) {
    var first = scope.fork(this::readFirst);
    var second = scope.fork(this::readSecond);

    scope.join();

    if (first.state() == StructuredTaskScope.Subtask.State.SUCCESS) {
        consume(first.get());
    } else {
        logFailure(first.exception());
    }

    if (second.state() == StructuredTaskScope.Subtask.State.SUCCESS) {
        consume(second.get());
    } else {
        logFailure(second.exception());
    }
}
~~~

Do not call `get()` on a failed or incomplete subtask. `get()` and `exception()` may only be called by the owner after `join()` completes and the corresponding state is valid.

## 10. Setting a Timeout for the Entire Scope

Java 25 allows setting a timeout when opening a scope via `Configuration.withTimeout(Duration)`. The timeout starts counting from when the scope is opened, not from when `join()` is called.

~~~java
Dashboard loadWithDeadline(String userId)
        throws InterruptedException {
    var joiner = StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow();
    var timeout = Duration.ofMillis(800);

    try (var scope = StructuredTaskScope.open(
            joiner,
            configuration -> configuration.withTimeout(timeout))) {

        var profile = scope.fork(() -> userService.fetch(userId));
        var orders = scope.fork(() -> orderService.fetchRecent(userId));
        var alerts = scope.fork(() -> alertService.fetch(userId));

        scope.join();

        return new Dashboard(profile.get(), orders.get(), alerts.get());
    } catch (StructuredTaskScope.TimeoutException e) {
        throw new DashboardTimeoutException("Dashboard deadline exceeded", e);
    }
}
~~~

When the timeout expires before or while `join()` is waiting, the scope is cancelled, unfinished child threads receive interrupts, and `join()` throws `StructuredTaskScope.TimeoutException`.

### Scope Timeout Does Not Replace I/O Timeouts

A scope timeout is a deadline for the unit of work. It does not guarantee that every underlying API automatically stops immediately. Combine:

- HTTP connect/read/request timeouts.
- Query timeout or cancellation API of the database driver.
- Interruption checks inside CPU-bound loops.
- Cleanup in `finally` or `try`-with-resources.

If a native call or library does not respond to interrupts, the scope must still wait for that thread to finish inside `close()`. Do not set a short timeout and assume resources are already released at the exact moment of timeout.

## 11. Handling Owner Interruption

`join()` throws `InterruptedException` if the owner is interrupted while waiting. When that happens, the scope is still closed by `try`-with-resources; `close()` cancels remaining subtasks and waits for them to finish.

~~~java
Result runTasks() throws InterruptedException {
    try (var scope = StructuredTaskScope.open()) {
        var a = scope.fork(this::taskA);
        var b = scope.fork(this::taskB);

        scope.join();
        return new Result(a.get(), b.get());
    }
}
~~~

If the calling layer wants to turn interruption into a request cancellation state, it can let `InterruptedException` propagate or handle it at the boundary:

~~~java
try {
    return service.runTasks();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new RequestCancelledException(e);
}
~~~

Restore the interrupt status only when the current layer caught and does not continue propagating `InterruptedException`. Do not turn interruption into a fake successful result.

## 12. Nested Scopes and Closing Order

A subtask can open a child scope to subdivide work further. This structure forms a task tree:

~~~text
Request scope
├── Load profile
└── Load recommendations
    ├── Query catalog
    └── Query ranking
~~~

Each child scope must be closed before the parent subtask finishes. `try`-with-resources creates a closing order opposite to the opening order:

~~~java
Recommendation loadRecommendations(String userId)
        throws InterruptedException {
    try (var child = StructuredTaskScope.open()) {
        var catalog = child.fork(() -> catalogService.find(userId));
        var ranking = child.fork(() -> rankingService.rank(userId));

        child.join();
        return new Recommendation(catalog.get(), ranking.get());
    }
}
~~~

When the `loadRecommendations` subtask ends, the child scope has already closed. The parent scope sees only one subtask outcome; it does not need to manage grandchild threads directly. Do not let a child scope escape the lexical lifetime of the parent subtask.

## 13. Sharing ScopedValue with Child Tasks

When `StructuredTaskScope` is opened, it captures active `ScopedValue` bindings on the owner thread. Subtasks forked in the scope inherit those bindings. This is an appropriate way to share immutable request context without passing it manually through every parameter.

~~~java
static final ScopedValue<RequestContext> REQUEST =
        ScopedValue.newInstance();

Response handle(RequestContext context) throws InterruptedException {
    return ScopedValue.where(REQUEST, context).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            var a = scope.fork(() -> serviceA.load(REQUEST.get()));
            var b = scope.fork(() -> serviceB.load(REQUEST.get()));
            scope.join();
            return new Response(a.get(), b.get());
        }
    });
}
~~~

Bindings at the time of `open()` are captured for the scope. When forking, current bindings must match the captured bindings; otherwise, the API may throw `StructureViolationException`. This rule prevents a child task from inheriting a binding that will be torn down before the child task finishes.

Values shared across multiple threads should be immutable or properly synchronized. `ScopedValue` does not make a mutable object thread-safe.

## 14. Common Lifecycle Management Mistakes

| Wrong Practice | Consequence | Fix |
| --- | --- | --- |
| Opening scope without `try`-with-resources | Scope may not close on every exception branch | Use lexical scope and automatic `close()`. |
| Forking and exiting block without calling `join()` | Scope is closed/cancelled, then `close()` throws `IllegalStateException` | Call `join()` once after the forking phase. |
| Calling `Subtask.get()` before `join()` | Result not ready and API rejects access | Wait for `join()` and then read. |
| Calling `fork()` after `join()` | Violates scope lifecycle | Complete all forks before joining. |
| Calling `join()` from another thread | Violates owner-thread rule | Only the owner that opened the scope forks/joins/closes. |
| Swallowing `InterruptedException` in a subtask | `close()` may wait a very long time | Clean up resources, preserve interrupt or rethrow to exit. |
| Using I/O APIs with no timeout | Task may fail to respond to interrupts | Configure timeouts/cancellation on client or driver. |
| Sharing streams/cursors without an owner | May close prematurely or leak resources | Assign a single owner; close at the proper boundary. |
| Treating timeout as a thread-kill command | Thread may still be running | Design cooperative cancellation and cleanup. |
| Using `ShutdownOnFailure` constructor from old preview | Does not match Java 25 API | Use `open(Joiner...)` from JEP 505. |

## 15. Hands-on Exercises

### Exercise A — Ensure Scope Always Closes

Create two subtasks reading data from two sources. Make one subtask throw an intentional exception.

**Pass condition:** `join()` reports the failure, the remaining subtask receives interruption, its resources are closed, and the parent method does not return before child threads finish.

### Exercise B — Prove close Waits for Child Tasks

Create a subtask using `try`-with-resources to open a test resource. When the subtask receives an interrupt, record cleanup in `finally` and then exit.

**Pass condition:** verify cleanup completes before code after the scope's `try`-with-resources runs.

### Exercise C — Timeout and I/O Cancellation

Set `withTimeout(Duration.ofMillis(...))`, calling a test HTTP endpoint with latency longer than the deadline.

**Pass condition:** the scope throws `TimeoutException`, the client request is cancelled or times out per HTTP client configuration, the response body is closed, and no child tasks remain running in the background.

### Exercise D — Compare Joiners

Run the same set of tasks with `awaitAllSuccessfulOrThrow()`, `anySuccessfulResultOrThrow()`, and `awaitAll()`.

**Pass condition:** accurately describe when the scope cancels siblings, the return type of `join()`, and how the owner reads subtask states.

### Exercise E — Nested Scopes

Create a request scope in which one subtask opens a child scope with two grandchild tasks.

**Pass condition:** the child scope finishes before the parent subtask completes; no grandchild threads remain running after the request scope closes.

## 16. Pre-Application Checklist

- [ ] Use the right JDK 25 and enable preview for both compile and runtime.
- [ ] Open the scope with `StructuredTaskScope.open(...)` inside `try`-with-resources.
- [ ] Only the owner thread calls `fork`, `join`, `close`.
- [ ] Complete the forking phase before calling `join()` exactly once.
- [ ] Only read `Subtask.get()` or `exception()` after joining.
- [ ] Choose `Joiner` per business policy: all succeed, any succeeds, or await all.
- [ ] Set scope timeout and I/O timeouts aligned with the request deadline.
- [ ] Each subtask closes its own streams, responses, statements, and resources.
- [ ] Subtasks respond to interruption and do not swallow `InterruptedException`.
- [ ] Do not assume `close()` can forcibly stop a native call or uninterruptible API.
- [ ] Child scopes close before the parent subtask finishes.
- [ ] Shared `ScopedValue` values are immutable or synchronized.
- [ ] Re-read Javadoc and recompile when upgrading JDK because Structured Concurrency remains preview.

## 17. Official References

1. [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): status and API design in JDK 25.
2. [Java SE 25 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `fork`, `join`, `close`, owner thread, cancellation, and timeout.
3. [Java SE 25 — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): completion policies and how outcomes are aggregated.
4. [Java SE 25 — StructuredTaskScope.Configuration](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html): timeout, thread factory, and scope name.
5. [Oracle Java 25 — Structured Concurrency](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): workflow for opening a scope, forking, joining, handling results, and closing the scope.
6. [Oracle Java 25 — javac command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--enable-preview` option combined with `--release`.
7. [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): subsequent preview changes in JDK 26, underscoring that the API remains subject to change.

**Key takeaway:** `join()` determines the outcome; `close()` enforces the lifecycle. When the scope closes, incomplete tasks are interrupted and the owner waits for them to finish. That guarantee is only useful if every subtask responds to interruption and closes its own resources. Use `try`-with-resources, deliberate timeouts, and clear ownership to avoid letting threads or resources outlive the request that created them.
