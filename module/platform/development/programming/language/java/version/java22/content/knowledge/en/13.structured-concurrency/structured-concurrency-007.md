# Timeouts, Processing Deadlines, and Closing Scopes When Subtasks Are Still Running

## 1. Goals and API Milestone Used

When a request splits into multiple subtasks, timeouts must be understood alongside the lifecycle of those tasks. A request whose useful time budget has expired may still need to wait for subtasks to respond to cancellation and release resources.

This article belongs to the **Structured Concurrency** chapter of the Java 22 module, focusing on principles that continue to apply in modern Java. **The examples use the exact JDK 27 API; `StructuredTaskScope` is still preview in this version.** Preview must be enabled at both compilation and execution. See [JDK 27 StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

Goals of this article:

- Distinguish relative timeouts, deadlines, and scope-closing duration.
- Set a shared budget for subtasks.
- Properly handle timeouts, task failures, and owner-thread interruption.
- Explain why timeout expiration does not mean the method has returned yet.
- Design cancellable tasks and propagate remaining budget across processing layers.

The examples do not use the older Java 22 preview API. When running the exercises, select JDK 27 for both `javac` and `java`; do not assume code using one version's preview features can be used unmodified on another version.

## 2. Three Concepts to Keep Separate

| Concept | Question It Answers | Common Representation |
| --- | --- | --- |
| Relative timeout | From the start, how long is allocated? | `Duration.ofMillis(250)` |
| Deadline | By what instant must the result be ready? | `Instant` |
| Scope close completion | When have all subtask threads in the scope terminated? | `close()` completes |

Suppose a screen needs to fetch a user profile and inventory concurrently. If inventory returns after five seconds while the screen only had a 250 ms budget, that result arrived too late to satisfy the original request.

Nevertheless, no longer needing a result and a task terminating are two different milestones. A task might currently be:

- Waiting for an I/O operation to respond.
- Processing a large chunk of data.
- Exiting a loop after receiving a cancellation signal.
- Running `finally` to release resources.

You must account for this work when designing request latency.

### When Does a Scope's Timeout Start?

In the API in use, a timeout is configured via `Configuration.withTimeout(Duration)` and starts when the scope is opened, not when `join()` is called. Therefore, preparation and forking inside the scope also consume the budget. When time expires before or during waiting, the scope is cancelled. See [configuring and opening a scope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#open(java.util.function.UnaryOperator)).

Expected illustration:

```text
0 ms                  90 ms                            250 ms
| open scope          | call join                      | timeout expires
|---- preparation ----|-------- continue waiting ------|
```

At the 90 ms mark, roughly 160 ms of budget remains, not a fresh 250 ms interval.

For comparison, `Future.get(timeout, unit)` bounds the duration of that single wait call; the expiration of the wait itself is not a call to cancel the task. See [Future.get with timeout](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html#get(long,java.util.concurrent.TimeUnit)).

## 3. Complete Example: Setting a Timeout for Two Tasks

Save the following program as `TimeoutScopeDemo.java`:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class TimeoutScopeDemo {
    record Dashboard(String profile, int stock) {}

    static Dashboard loadDashboard(Duration timeout)
            throws InterruptedException, ExecutionException {
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("Timeout phải dương");
        }

        try (var scope = StructuredTaskScope.<Object>open(
                config -> config
                        .withName("dashboard")
                        .withTimeout(timeout))) {

            var profile = scope.fork(TimeoutScopeDemo::readProfile);
            var stock = scope.fork(TimeoutScopeDemo::readStock);

            scope.join();

            return new Dashboard(profile.get(), stock.get());
        }
    }

    private static String readProfile() throws InterruptedException {
        Thread.sleep(Duration.ofMillis(70));
        return "user-42";
    }

    private static int readStock() throws InterruptedException {
        try {
            Thread.sleep(Duration.ofSeconds(2));
            return 8;
        } finally {
            System.out.println("stock: đã đi qua finally");
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        long started = System.nanoTime();

        try {
            var result = loadDashboard(Duration.ofMillis(250));
            System.out.println(result);
        } catch (ExecutionException exception) {
            if (exception.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.out.println("Hết thời gian xử lý; scope đã đóng.");
            } else {
                throw exception;
            }
        } finally {
            long elapsedMillis =
                    (System.nanoTime() - started) / 1_000_000;
            System.out.println("Thời gian quan sát: "
                    + elapsedMillis + " ms");
        }
    }
}
```

In the directory containing the file, run with JDK 27:

```powershell
javac --enable-preview --release 27 -encoding UTF-8 TimeoutScopeDemo.java
if ($LASTEXITCODE -ne 0) {
    throw 'Bien dich that bai.'
}
java --enable-preview TimeoutScopeDemo
```

Compile and run flags are documented in [javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) and [java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

### Reading the Example by Control Flow

1. `loadDashboard` opens a scope with a 250 ms budget.
2. Two tasks are forked; one simulates fast profile reading, the other simulates slow inventory reading.
3. The owner calls `join()` to get the outcome under the coordination policy.
4. When timeout occurs, the sleeping inventory task can receive an interrupt and execute `finally`.
5. `loadDashboard` only exits completely after automatic scope closure.
6. `main` handles the exception and records the total observed duration.

Under the default policy of `open(configOperator)` in JDK 27, task failures or timeouts are reported via `ExecutionException`. The marker for a scope cancelled by timeout is `StructuredTaskScope.CancelledByTimeoutException` in `getCause()`. See [timeout marker definition](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.CancelledByTimeoutException.html).

Output from a run can look like:

```text
stock: đã đi qua finally
Hết thời gian xử lý; scope đã đóng.
Thời gian quan sát: <a measured value> ms
```

Do not assert that the measurement must equal exactly 250 ms. Scheduling, receiving interrupts, running cleanup, and logging all affect the measurement. On a heavily loaded system, even the start time of subtasks can differ from expectations.

## 4. Why Does `join` Report Timeout While `close` Still Waits?

The lifecycle to understand is:

```text
Open scope
    -> Fork tasks
    -> Wait for coordinated result
    -> Budget expires: request cancellation of unfinished tasks
    -> join reports outcome
    -> close waits for task threads to finish
    -> Only then can the enclosing method exit
```

`close()` cancels the scope if needed, then waits for all task threads in the scope to finish. If the owner is interrupted while closing, it still continues waiting and completes with the interrupt status set. See [JDK 27 close contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#close()).

That is why the program does not let subtasks continue running beyond the scope's lifetime. In return, a task that ignores cancellation can prolong exiting the scope.

`close()` does not replace `join()`. Once tasks have been forked, the owner must attempt to call `join()` to obtain the outcome. If this step is skipped, `close()` still waits to close and then throws `IllegalStateException`; when another exception is already propagating out, the closing error may appear in the suppressed list. Fork, join, and close operations must be performed by the owner.

### `catch` Placement Determines Which Milestone You Observe

```java
try (var scope = StructuredTaskScope.<Object>open(
        config -> config.withTimeout(Duration.ofMillis(250)))) {
    scope.fork(TimeoutScopeDemo::readStock);

    try {
        scope.join();
    } catch (ExecutionException exception) {
        // Outcome received from join, but the scope is still open.
        System.out.println("join đã báo lỗi");
        throw exception;
    }
} catch (ExecutionException exception) {
    // Automatic close has already run before reaching here.
    System.out.println("đã ra khỏi scope");
    throw exception;
}
```

This snippet illustrates where to place `catch` inside a method declaring the corresponding exceptions; it does not replace the full program in section 3.

With `try`-with-resources, `catch` clauses attached to the statement sit outside automatic resource closing. If you need to inspect additional exceptions thrown while closing, examine `getSuppressed()` as well rather than only logging the message string. This rule is described in [JLS 14.20.3](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.20.3).

A `return` statement inside the `try` block must also pass through resource closing before the result is delivered to the caller. Therefore, returning a fallback from inside the scope does not create an immediate exit if subtasks have not finished yet.

### Observing Slow Cleanup

To practice, replace `readStock` in the program with the following method:

```java
private static int readStock() throws InterruptedException {
    try {
        Thread.sleep(Duration.ofSeconds(2));
        return 8;
    } finally {
        System.out.println("stock: bắt đầu cleanup mô phỏng");
        Thread.sleep(Duration.ofMillis(400));
        System.out.println("stock: cleanup mô phỏng hoàn tất");
    }
}
```

The first `sleep` can be interrupted when the scope times out. `InterruptedException` from that call clears the interrupt status; in a run with only this single cancellation, the simulated cleanup can still sleep for about 400 ms. See [Thread interrupt mechanism](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html#interrupt()).

If the task started as expected, total observed duration typically includes both the time until timeout and the cleanup duration. Another interrupt or different scheduling conditions can alter the sequence.

This is a simulation to observe scope closing duration. In application code, cleanup should do the necessary resource release and exit quickly; avoid adding slow work that does not serve closing resources.

## 5. Converting a Deadline into Remaining Budget

A relative timeout suits a single processing layer. When a request traverses multiple layers, a deadline expresses a single desired completion timestamp.

Suppose the total request budget is 800 ms:

```text
Receive request     Auth complete       Call services
0 ms                120 ms              ~680 ms left
|----- 120 ms ------|---------------------------> 800 ms deadline
```

If each layer created a fresh 800 ms timeout, total allowed time would grow beyond intent. Downstream layers need to use the remaining budget.

Add the following two imports to the example in section 3:

```java
import java.time.Instant;
import java.util.concurrent.TimeoutException;
```

Then add the method to `TimeoutScopeDemo`:

```java
static Dashboard loadBefore(Instant deadline)
        throws InterruptedException, ExecutionException, TimeoutException {
    Duration remaining = Duration.between(Instant.now(), deadline);

    if (remaining.isZero() || remaining.isNegative()) {
        throw new TimeoutException(
                "Yêu cầu đã hết hạn trước khi mở scope");
    }

    return loadDashboard(remaining);
}
```

Converting `Instant` to `Duration` to configure a scope is described in [`Configuration.withTimeout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html#withTimeout(java.time.Duration)).

Here there are two different expiration-reporting sources:

| Detection Point | How Reported in the Example |
| --- | --- |
| Deadline already passed before opening scope | Application code proactively throws `java.util.concurrent.TimeoutException` |
| Scope expires while executing | `join()` under default policy throws `ExecutionException` with cause `CancelledByTimeoutException` |

The `TimeoutException` in `loadBefore` is created by application code itself. It is not a direct timeout exception thrown by `join()` in the JDK 27 example.

Compute remaining time right before starting the bounded work. If there is another long wait between computing `remaining` and opening the scope, that value no longer reflects the actual remaining budget.

## 6. Using a Monotonic Clock for Budgets Within the Same JVM

`Instant` is convenient when exchanging a wall-clock timestamp. For measuring elapsed durations within the same JVM, `System.nanoTime()` is more suitable than a wall clock. Its absolute value has no meaning as a UTC timestamp and must not be sent to another JVM for comparison. See [`System.nanoTime`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#nanoTime()).

A small budget class can be added as a nested class in `TimeoutScopeDemo`:

```java
static final class RequestBudget {
    private final long startedNanos;
    private final long totalNanos;

    RequestBudget(Duration total) {
        if (total.isZero() || total.isNegative()) {
            throw new IllegalArgumentException("Ngân sách phải dương");
        }

        totalNanos = total.toNanos();
        startedNanos = System.nanoTime();
    }

    Duration remaining() throws java.util.concurrent.TimeoutException {
        long elapsed = System.nanoTime() - startedNanos;

        if (elapsed >= totalNanos) {
            throw new java.util.concurrent.TimeoutException(
                    "Không còn ngân sách xử lý");
        }

        return Duration.ofNanos(totalNanos - elapsed);
    }
}
```

This class serves short request budgets, such as a few hundred milliseconds or a few seconds. Each time a new stage is about to start, call `remaining()` again instead of storing and reusing an old computed `Duration`.

Example in a handler method declaring the corresponding exceptions:

```java
var budget = new RequestBudget(Duration.ofMillis(800));

// Subsequent stages after this point share the budget consumption.
Dashboard dashboard = loadDashboard(budget.remaining());
```

If another service-call layer exists, pass the same `budget` object to that layer so it fetches remaining time right before starting its operation. If the service's own cap is 200 ms and the request budget has 130 ms left, grant at most 130 ms for that call.

Two design principles:

- For the same request, layers share one root budget.
- An operation's budget never exceeds the request's remaining time.

This remains a cooperative budgeting mechanism. Between measurement and operation start there is always a small transition gap; it does not provide hard real-time guarantees.

## 7. Subtasks Must Respond to Cancellation

The scope can send an interrupt signal, but task code decides whether it exits early.

For a task calling an interruptible method like `Thread.sleep`, let `InterruptedException` propagate when there is no reason to handle it locally. The `readProfile` and `readStock` methods in the example chose this approach.

For long computational sections, place check points between units of work:

```java
static long sumValues(int[] values) throws InterruptedException {
    long sum = 0;

    for (int value : values) {
        if (Thread.interrupted()) {
            throw new InterruptedException("Dừng phép tính theo yêu cầu hủy");
        }

        sum += value;
    }

    return sum;
}
```

In this pattern, `Thread.interrupted()` both checks and clears the flag so the method signals interruption via `InterruptedException`. If you only want to observe status without clearing the flag, use `Thread.currentThread().isInterrupted()`. See [`Thread.interrupted`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html#interrupted()).

Avoid catching `InterruptedException` and continuing a long operation as if no cancellation request occurred. If an API boundary cannot declare this exception, end the work according to that boundary's contract and restore the interrupt status when appropriate.

### Owner Work Must Also Be Short

A timeout is not a mechanism that forcibly aborts arbitrary Java code in the owner. If the owner runs a long computation between forks and `join()`, that step can still slow down the request.

In a loop creating many tasks, you can check `scope.isCancelled()` to avoid preparing extra work after the scope has already been cancelled. This check only reports cancellation status; it does not prove child threads have finished.

Keep the forking phase short and always proceed to the result-coordination point per the intended structure. With nested scopes, each layer must close the scope it opened before the outer layer finishes.

### When Scope Closing Takes Long

There are three categories of causes to distinguish:

| Cause Category | Design Direction |
| --- | --- |
| Task does not check cancellation in long computation | Split work into small enough chunks and add checkpoints |
| Library waits on an operation unresponsive to interrupts | Use the library's own supported timeout/cancellation mechanism |
| Cleanup does too much work or waits unboundedly | Narrow cleanup and bound any waiting calls inside it |

Reserving a portion of expected budget for cleanup can help meet latency targets. However, `withTimeout` does not place a separate bound on `close()`. If you need a hard boundary for work that cannot be cancelled cooperatively, design a separate execution boundary, such as a separately managed process.

## 8. Coordinating Scope Timeouts with I/O Timeouts

A budget for the whole task group and a timeout on an I/O operation solve two related layers of problems. For example, when a subtask sends an HTTP request, you can set a per-request timeout based on remaining budget.

Add imports:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeoutException;
```

The following method can be placed in `TimeoutScopeDemo` alongside `RequestBudget`:

```java
static String fetchText(
        HttpClient client,
        URI uri,
        RequestBudget budget)
        throws IOException, InterruptedException, TimeoutException {

    Duration remaining = budget.remaining();
    Duration perCallLimit = Duration.ofMillis(200);

    Duration requestTimeout =
            remaining.compareTo(perCallLimit) < 0
                    ? remaining
                    : perCallLimit;

    var request = HttpRequest.newBuilder(uri)
            .timeout(requestTimeout)
            .GET()
            .build();

    var response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());

    return response.body();
}
```

The caller supplies an appropriate `HttpClient` and URI. This method illustrates time bounding and does not yet set business policy for HTTP status codes.

`HttpRequest.Builder.timeout` has its own timeout contract and can lead to `HttpTimeoutException`. See [HTTP request timeout](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration)).

If `fetchText` is forked in the default scope:

- An HTTP timeout occurring first can fail the task; the cause of `ExecutionException` will reflect the task failure.
- Overall scope timeout is reported via the `CancelledByTimeoutException` marker as in section 3.
- The owner being interrupted while waiting is a separate control path.

Do not lump all three under a single “slow request” label. Distinguishing them identifies which layer is consuming the budget.

With HTTP, client-side cancellation also does not guarantee the remote system has not processed the request. The `HttpClient.send` contract states that attempts to cancel an exchange upon interruption may happen after the request was already sent. Therefore, if a data-mutating operation is retried, business design must account for the possibility that the prior attempt took effect. See [`HttpClient.send`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html#send(java.net.http.HttpRequest,java.net.http.HttpResponse.BodyHandler)).

## 9. Classifying Outcomes and Deciding Handling

The following table applies to a scope opened with `open(configOperator)` as in the example, using JDK 27's default policy:

| Situation | Signal at Coordination Point | Handling Direction |
| --- | --- | --- |
| All required tasks succeed | `join()` completes normally | Read results and build response |
| One task fails | `ExecutionException` carrying task error in cause | Classify business or dependency failure |
| Scope cancelled by timeout | `ExecutionException` with cause `CancelledByTimeoutException` | Apply request expiration policy |
| Owner interrupted before or during wait | `InterruptedException` | Allow cancellation to propagate, perform cleanup |
| Cleanup still running | Not yet past scope closing | Wait for close and investigate slow shutdown cause |

If replaced with a custom `Joiner`, read that joiner's outcome contract. JDK 27 permits different policies and exception types; a custom joiner can even produce a result for timeout cases. See [`StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

Fallback policy must also be defined explicitly: which data is mandatory, which can use cached values, and whether expired results retain value. Place that decision in the layer that understands business requirements. Even when a fallback is chosen, scope closing still must complete.

When a timeout and a dependency failure happen close together, handle the actual observed outcome. Do not use the order of log lines from multiple threads as sole proof of root cause.

## 10. Observing and Practicing

To distinguish waiting for results from reclaiming work, record three milestones:

```text
scope_opened      join_outcome                 scope_closed
     |-----------------|----------------------------|
       execution phase      closing and exit phase
```

In the example with a `catch` directly around `join()`, `join_outcome` is recorded in the inner catch; `scope_closed` is recorded after the `try`-with-resources statement or in the outer catch. Use `System.nanoTime()` for deltas within the same JVM.

When reading logs, you need to know which request the scope belongs to, what the outcome was, which tasks were stopping, and how long closing took. The name `dashboard` in the example helps identify the work boundary; real application code can attach a request identifier in the observability system.

Try the following scenarios with the program from section 3:

| Change | What to Observe |
| --- | --- |
| Lower sleep times of both tasks below budget | `Dashboard` result built after `join` succeeds |
| Keep one task slow and cleanup short | Timeout marker and scope exit timing |
| Use the `readStock` version with 400 ms simulated cleanup | Gap between `join_outcome` and `scope_closed` |
| Have a task throw before timeout | Cause is the task failure instead of the general timeout marker |
| Pass an already-elapsed deadline to `loadBefore` | Application code rejects before opening the scope |
| Consume part of `RequestBudget` then call service | Granted budget is the remaining portion |

When writing tests for concurrent scenarios, use synchronization primitives like latches to control when tasks start and when cleanup is allowed to finish. Avoid tests that rely solely on total duration equaling an exact millisecond number.

Before applying this pattern to a real request, determine: where the budget starts, who passes remaining time, how tasks respond to interrupts, and which resources must close before the scope can end.
