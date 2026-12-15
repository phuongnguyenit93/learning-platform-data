# Designing Deadlines, Timeouts, and Executor Management Under Current Java APIs

**Topic:** Java 8 → Task Composition → Designing deadlines, timeouts, and executor management under current Java APIs.

In Java applications handling HTTP, database queries, payments, or composing multiple service calls, an asynchronous task can **run for too long**. To protect user latency and system resources, you must design three related yet **non-synonymous** elements:

1. **Deadline (for the entire request):** a point in time or time budget after which the request is no longer useful.
2. **Timeout (maximum wait time for one operation):** a limit on waiting for one result or completing one stage.
3. **Executor (where work executes):** responsible for threads, queues, load limits, task rejection, and resource lifecycle.

An API like **CompletableFuture.orTimeout(...)** does not guarantee **stopping an actual HTTP request**, nor does it solve thread-pool overload by itself. Conversely, an executor with many threads cannot replace a deadline policy and does not make timed-out operations safe automatically.

**Core message:** propagate a **remaining budget** across the entire pipeline, set timeouts on both the **result-waiting layer** and **real I/O** where supported, manage executors as long-lived resources, bound concurrency, and handle cleanup/cancellation under explicit contracts.

Complete examples run on **Java 17+**, except sections explicitly marked **Java 21+**. Capabilities added after Java 8 are annotated with their specific version; deprecated APIs are never used as default solutions. Points relating to **Java SE 27** are verified against current API docs; features still in preview will **not** be presented as stable APIs.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **timeout**, **deadline**, **TTL**, **cancellation**, and **shutdown**.
2. Explain why **three steps each with a 1-second timeout** can make the total request take nearly 3 seconds.
3. Design a single time budget and compute remaining time using **System.nanoTime()**.
4. Know when to use **Instant/Clock** vs. **monotonic elapsed time**.
5. Understand **CompletableFuture.orTimeout**, **completeOnTimeout**, **copy**, and **delayedExecutor** accurately.
6. Distinguish **Future.get(timeout)** timeouts from completing a future with a timeout error.
7. Never confuse a **timed-out/cancelled future** with **I/O work having actually stopped**.
8. Chain dependent steps with **thenCompose** and propagate the deadline through every step.
9. Choose an appropriate executor, thread count, bounded queue, and **RejectedExecutionHandler**.
10. Design **shutdown/awaitTermination/shutdownNow** without leaking threads.
11. Understand when **virtual threads** (Java 21+) fit and why load limits are still needed.
12. Write deterministic deadline/timeout unit tests without relying on `Thread.sleep`.
13. Observe metrics for timeouts, queues, and latency, and prevent retries from amplifying overload.
14. Accurately identify the preview status of **StructuredTaskScope** in current JDK releases.

## 2. Six Concepts That Must Stay Separate

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Timeout** | How long may one operation wait at most? | Database query has a 300ms timeout |
| **Deadline** | Before what limit must the entire request finish? | HTTP response has 800ms left |
| **Cancellation** | When the result is no longer wanted, is underlying work stopped? | User closes page, abort running query |
| **Executor** | Who runs callbacks, tasks, and queues? | Pool of 4 worker threads + bounded queue |
| **TTL (time to live)** | How long is a piece of data or session valid? | Token expires after 15 minutes |
| **Scheduled work** | When is work started? | Run job at 09:00 or after 5 minutes |

**Operation timeout** is an operational policy; **TTL** is usually a business validity window for data. Both can be expressed as `Duration`, yet they must not be used interchangeably.

A **Deadline** can be represented by:

- An **Instant** for logging, passing across processes/APIs, or explaining to users.
- A **monotonic-clock budget** for deciding how much time has been spent inside a single JVM.

The two representations serve different goals. An `Instant` can be exchanged across machines; a `System.nanoTime()` value **has no epoch** and **must never be sent** as an absolute timestamp to another machine.

## 3. Diagram of a Request With Multiple Dependent Steps

Suppose an API has three steps:

~~~text
Request arrives
   │ total budget = 1,000ms
   ▼
A. Load profile      260ms
   │ 740ms left
   ▼
B. Compute limit     410ms
   │ 330ms left
   ▼
C. Confirm           280ms
   │ 50ms left
   ▼
Return response before deadline
~~~

An easy mistake:

~~~text
A has timeout 1,000ms
B has timeout 1,000ms
C has timeout 1,000ms

Worst-case total time ≈ 3,000ms + queue/overhead.
~~~

**If the entire request only has 1,000ms**, step B must know how much time A spent; C must know how much A and B together consumed. Thus remaining time must not "reset" to one second at each new step.

### 3.1. Overall Time Budget

A simple strategy:

~~~text
remaining = originalBudget - elapsedSinceRequestStart

Each step:
    if remaining <= 0 → budget exhausted, do not start more work
    if remaining > 0  → invoke task with timeout <= remaining
    after step finishes → recompute remaining
~~~

**Note:** This budget calculation bounds **total elapsed time**; it does not automatically stop underlying work. Add HTTP client, JDBC/database, or cancellation timeouts appropriate to each subsystem.

### 3.2. Deadlines Are Not Added Across Stages

With **thenCompose(A).thenCompose(B).thenCompose(C)**, create the deadline at the **request boundary** and pass **the same deadline** into every step. An individual stage may have a cap smaller than the total budget—for example, B capped at 200ms—yet B must never be granted more time than the request has left.

~~~text
stepTimeout = min(remainingOverall, maxAllowedForThisStep)
~~~

When 0ms remain, choose **fail fast** or a contract-approved fallback instead of queuing useless new work.

## 4. Why Measure Timeouts With System.nanoTime()?

**System.nanoTime()** is the source for elapsed time within the same JVM. Its absolute value has an arbitrary origin, can be negative, and **is unrelated to UTC**.

For a duration such as 500ms:

~~~java
long start = System.nanoTime();

// Perform work.
long elapsed = System.nanoTime() - start;
~~~

To check whether the allowed time has elapsed:

~~~java
long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(500);
boolean timedOut =
        System.nanoTime() - start >= timeoutNanos;
~~~

These are illustrative snippets requiring `import java.util.concurrent.TimeUnit` in the second snippet.

**Prefer subtraction** over comparing **System.nanoTime() >= start + timeoutNanos**. Per `System.nanoTime()` documentation, adding to create an absolute point can suffer overflow issues around its arbitrary origin.

**Subtraction limit:** The `nanoTime` contract explains that the difference between two readings in the same JVM is meaningful over real intervals **under roughly 292 years**. Service timeouts are vastly shorter.

### 4.1. Why Not Use Instant.now() to Measure Internal Budgets?

**Instant.now()** reflects the system wall clock, which can jump due to time synchronization or configuration changes. It fits **createdAt**, **expiresAt** in wall-clock time, logs, or API contracts.

For **request elapsed time inside a single JVM**, `System.nanoTime` is more suitable because it does not rely on epoch/wall-clock arithmetic.

**Do not infer that nanoTime measures with true single-nanosecond precision** merely because its unit is nanoseconds; actual resolution depends on the platform.

### 4.2. When Is Instant the Right Choice?

- "Token expires at **2026-04-01T10:15Z**": use `Instant`.
- "This request has **250ms left to finish inside this JVM**": use a monotonic budget.
- "Deadline received from another system": receive an `Instant` with an explicit offset, compare with an appropriate `Clock`, compute **remaining Duration**, and convert into a local monotonic budget at your boundary.
- "Deadline for an HTTP call": attach timeouts to the HTTP client and/or request context itself; a `CompletableFuture` wrapper is not enough.

## 5. A Testable MonotonicBudget Pattern

In production, the ticker source is **System::nanoTime**. In unit tests, you can inject a **LongSupplier** backed by an **AtomicLong**, allowing tests to advance time without sleeping.

Save as **MonotonicBudgetDemo.java**:

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

public class MonotonicBudgetDemo {
    static final class Budget {
        private final LongSupplier ticker;
        private final long startedAtNanos;
        private final long allowedNanos;

        Budget(Duration timeout, LongSupplier ticker) {
            Objects.requireNonNull(timeout);
            this.ticker = Objects.requireNonNull(ticker);

            if (timeout.isNegative() || timeout.isZero()) {
                throw new IllegalArgumentException(
                        "timeout must be positive");
            }

            // toNanos() can throw ArithmeticException
            // if Duration is too large to fit in a long.
            this.allowedNanos = timeout.toNanos();
            this.startedAtNanos = ticker.getAsLong();
        }

        long remainingNanos() {
            long elapsed =
                    ticker.getAsLong() - startedAtNanos;

            if (elapsed <= 0L) {
                return allowedNanos;
            }

            if (elapsed >= allowedNanos) {
                return 0L;
            }

            return allowedNanos - elapsed;
        }

        boolean expired() {
            return remainingNanos() == 0L;
        }
    }

    public static void main(String[] args) {
        AtomicLong fakeNanos =
                new AtomicLong(1_000_000_000L);

        Budget budget = new Budget(
                Duration.ofMillis(500),
                fakeNanos::get);

        System.out.println("startMs="
                + TimeUnit.NANOSECONDS.toMillis(
                        budget.remainingNanos()));

        fakeNanos.addAndGet(200_000_000L);

        System.out.println("after200Ms="
                + TimeUnit.NANOSECONDS.toMillis(
                        budget.remainingNanos()));

        fakeNanos.addAndGet(300_000_000L);

        System.out.println("after500Ms="
                + TimeUnit.NANOSECONDS.toMillis(
                        budget.remainingNanos()));

        System.out.println("expired=" + budget.expired());
    }
}
~~~

~~~bash
javac -encoding UTF-8 MonotonicBudgetDemo.java
java MonotonicBudgetDemo
~~~

**Deterministic stdout:**

~~~text
startMs=500
after200Ms=300
after500Ms=0
expired=true
~~~

**Explanation:**

1. The fake ticker starts at a test-chosen nanosecond value; that number is not a UTC timestamp.
2. The constructor captures the starting ticker mark and allowed duration.
3. The test advances the ticker using **AtomicLong.addAndGet**, without `Thread.sleep`.
4. After 200 simulated ms, 300ms remain; after 500 simulated ms, the budget is exhausted.
5. `remainingNanos` returns at least 0, never returning negative durations to callers.

**Pattern assumptions:** the ticker represents a reasonably advancing time source within the same JVM; timeout is small enough that **Duration.toNanos()** does not overflow and the span stays within practical `long` subtraction range. Against a fake clock intentionally moved backward, the example caps at the initial budget; in production, **System.nanoTime** is the right source for elapsed time.

### 5.1. Creating a Production Budget

A service can use:

~~~java
Budget budget = new Budget(
        Duration.ofMillis(800),
        System::nanoTime);
~~~

This is an illustrative snippet within a class defining `Budget` as above. **The budget is created once when the request starts**, not recreated per step.

### 5.2. Never Send Raw nanoTime Values Between JVMs

**System.nanoTime()** has an arbitrary origin **per JVM**. Never serialize `startedAtNanos` into HTTP headers for another machine to compare; their origins will not match.

Across service-to-service boundaries, pass an **Instant deadline**, a **remaining budget with explicit units**, or a protocol/framework deadline propagation mechanism. Each machine should compute a fresh **local monotonic budget** from the received info, accounting for clock skew, network transit, precision, and security policy.

## 6. What Timeout APIs Does CompletableFuture Have?

Common current APIs:

| API | Purpose | Which future is affected? |
| --- | --- | --- |
| **future.get(timeout, unit)** | Waits on the current thread up to a limit | **Does not complete** the original future when `get` times out |
| **future.orTimeout(timeout, unit)** | If incomplete, completes exceptionally with `TimeoutException` | **The future `orTimeout` was called on** |
| **future.completeOnTimeout(value, timeout, unit)** | If incomplete, completes normally with a fallback | **The future `completeOnTimeout` was called on** |
| **future.copy()** | Creates a dependent future tracking the original future's value | The copy is a separate future |
| **CompletableFuture.delayedExecutor(...)** | Schedules a command on an executor after a delay | Returns an `Executor`, not a future timeout |
| **ScheduledExecutorService.schedule(...)** | Schedules a task after a delay | Returns a `ScheduledFuture`, managed separately |
| **Future.cancel(...)** | Requests cancellation or completes with cancellation state | Implementation-dependent, **does not guarantee stopping I/O** |

**orTimeout**, **completeOnTimeout**, **copy**, and **delayedExecutor** were added in **Java 9**. All remain current APIs. For projects forced to compile on Java 8, use equivalent tools or client/scheduler timeouts; the Java 17+ examples in this lesson can use these APIs directly.

## 7. How Does Future.get(timeout) Differ from orTimeout?

**Future.get(500, MILLISECONDS)** can block the calling thread for up to 500ms. If no result arrives, it throws **TimeoutException** for that wait call.

~~~java
try {
    String result = future.get(500, TimeUnit.MILLISECONDS);
    // Use result.
} catch (TimeoutException ex) {
    // Calling thread timed out waiting.
}
~~~

This is an illustrative snippet with `future` of type **Future<String>** and matching imports.

**Important:** A failed **get(timeout)** **does not alter the future's completion state**. The future may keep running and complete later; another thread can still retrieve the result.

Conversely, **orTimeout(500, MILLISECONDS)** arranges for **that CompletableFuture itself** to complete exceptionally if it has not finished before the deadline.

~~~java
CompletableFuture<String> limited =
        original.orTimeout(500, TimeUnit.MILLISECONDS);
~~~

**limited and original are the exact same object**, not a copy. When the timer expires, that CompletableFuture holds an exceptional completion.

### 7.1. Comparison Table

| Case | What does the caller receive? | Source future after timeout |
| --- | --- | --- |
| **get(timeout)** | Checked `TimeoutException` from `get` | May remain **pending** |
| **orTimeout(...)** | Composed future with exceptional completion | Receiving future itself **is completed exceptionally** |
| **completeOnTimeout(...)** | Future with fallback value | Receiving future itself **is completed normally** |
| **copy().orTimeout(...)** | Copy branch can time out | Original future **is not completed by the branch timeout** |

**This is an important architectural distinction when the original future is shared.** One caller's timeout must not inadvertently break a future shared with another caller.

## 8. orTimeout and completeOnTimeout Mutate the Same Object

Both methods follow the contract of **returning the receiving CompletableFuture itself**:

~~~java
CompletableFuture<String> original =
        new CompletableFuture<>();

CompletableFuture<String> same =
        original.orTimeout(0, TimeUnit.MILLISECONDS);

// same == original is true.
~~~

This is a Java 9+ illustrative snippet, runnable on Java 17+.

**Do not confuse "chaining syntax" with "creating a new stage".** Methods like **thenApply** and **thenCompose** create dependent stages; **orTimeout**, by contrast, attaches a timer to the receiving future itself.

### 8.1. completeOnTimeout Fits Meaningful Fallbacks

~~~java
CompletableFuture<String> output =
        new CompletableFuture<String>()
                .completeOnTimeout(
                        "not-available",
                        2,
                        TimeUnit.SECONDS);
~~~

If the future is not done after 2 seconds, it completes **normally** with the fallback value. This fits optional cached data or secondary information that can be omitted.

**Do not use completeOnTimeout to return "payment succeeded" or "order placed"** if the real operation might still be running. Fallbacks must never lie about request side effects.

### 8.2. TimeoutException Does Not Prove Remote Work Stopped

When a future times out, HTTP I/O, database queries, or executor tasks may continue executing.

~~~text
HTTP request ───────────── sending / server processing ──────►
      │
      └──── future.orTimeout(300ms)
                     │
                     └── caller sees TimeoutException

Remote side effects can occur even though the caller received no response.
~~~

To stop the actual request, you need **HTTP client cancellation/abort**, driver/database statement timeouts, or an appropriate protocol. **Tasks may not be safely cancellable** once writes have occurred; design idempotency and "unknown" states when outcomes are uncertain.

## 9. Creating an Isolated Timeout Branch With copy()

Because `orTimeout` mutates the completion of the receiving future, when a source future is shared among callers, a modern option is:

~~~java
CompletableFuture<T> view =
        original.copy().orTimeout(
                timeoutNanos,
                TimeUnit.NANOSECONDS);
~~~

This is a **generic illustrative snippet**, requiring properly typed `original` and `timeoutNanos`. **copy()** creates a new future tracking `original`'s result, attaching the timeout only to this copy branch.

**Key consequences:**

- The caller holding **view** can time out.
- The **original** future can stay pending and complete later.
- Other callers observing `original` do not get timed out by the `view` branch.
- **copy does not cancel actual work**; it isolates observation state, not transport.

### 9.1. Complete Example: timeout, copy, fallback, and get(0)

Save as **CompletableFutureTimeoutDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CompletableFutureTimeoutDemo {
    public static void main(String[] args) throws Exception {
        CompletableFuture<String> direct =
                new CompletableFuture<>();

        CompletableFuture<String> same =
                direct.orTimeout(0, TimeUnit.MILLISECONDS);

        System.out.println("sameObject=" + (same == direct));

        try {
            direct.join();
        } catch (CompletionException ex) {
            System.out.println("directCause="
                    + ex.getCause().getClass().getSimpleName());
        }

        CompletableFuture<String> pending =
                new CompletableFuture<>();

        try {
            pending.get(0, TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
            System.out.println("getTimeout="
                    + ex.getClass().getSimpleName());
        }

        System.out.println("stillPending=" + !pending.isDone());

        CompletableFuture<String> original =
                new CompletableFuture<>();

        CompletableFuture<String> view =
                original.copy().orTimeout(
                        0, TimeUnit.MILLISECONDS);

        try {
            view.join();
        } catch (CompletionException ex) {
            System.out.println("branchCause="
                    + ex.getCause().getClass().getSimpleName());
        }

        System.out.println("originalPending="
                + !original.isDone());

        original.complete("LATE");

        System.out.println("originalValue=" + original.join());

        CompletableFuture<String> fallback =
                new CompletableFuture<String>()
                        .completeOnTimeout(
                                "FALLBACK",
                                0,
                                TimeUnit.MILLISECONDS);

        System.out.println("fallbackValue=" + fallback.join());
    }
}
~~~

~~~bash
javac -encoding UTF-8 CompletableFutureTimeoutDemo.java
java CompletableFutureTimeoutDemo
~~~

**Stdout:**

~~~text
sameObject=true
directCause=TimeoutException
getTimeout=TimeoutException
stillPending=true
branchCause=TimeoutException
originalPending=true
originalValue=LATE
fallbackValue=FALLBACK
~~~

**Explanation:**

1. **same==direct** because `orTimeout` returns the receiving object itself.
2. When **direct** is pending and timeout is 0, the timeout timer completes it exceptionally.
3. **get(0, ...)** on a pending future throws `TimeoutException` to the caller, while **pending stays pending**.
4. **copy().orTimeout(0, ...)** creates a timed-out view; **original** is not completed by the branch timeout.
5. Afterward `original` can still **complete("LATE")**; the timed-out view does not change its outcome.
6. **completeOnTimeout("FALLBACK", 0, ...)** supplies the fallback value.

**Why timeout=0?** The example uses 0 to verify the contract immediately **without waiting on the clock**; the timeout condition still triggers via `CompletableFuture`'s mechanism. In production, use positive limits matching real deadlines.

## 10. Designing a Shared Deadline for a Multi-Step Pipeline

With **thenCompose**, a pipeline often looks like:

~~~text
loadUserAsync(id)
   │ User
   ▼
loadCartAsync(user)
   │ Cart
   ▼
reserveAsync(cart)
   │ Reservation
   ▼
respond
~~~

**Common mistake:** Attaching **orTimeout(800ms)** to every step, causing a request with "800ms left" to be re-granted 800ms at each step. This can stretch total latency to multiples of the target budget.

**Better design:**

1. Create the **overall budget** once at request start.
2. Before starting B, read **budget.remainingNanos()**.
3. If no time remains, fail fast or return a meaningful fallback.
4. If time remains, pass timeout **min(remaining, stepLimit)** down to the HTTP/DB client.
5. Create a **future view** of the whole pipeline bounded by remaining time.
6. On timeout, perform **transport cancel/abort** when safe and supported by the API.
7. Record uncertain outcomes if the remote side may already have received the task.

### 10.1. Never Set a Timeout Larger Than the Remaining Budget

A formula:

~~~text
overallBudget = 800ms
elapsed       = 470ms
remaining     = 330ms
stepLimit     = 500ms

effectiveTimeout = min(330ms, 500ms) = 330ms
~~~

Do not use `stepLimit=500ms` verbatim because the current step has no authority to exceed the overall deadline.

### 10.2. Re-Reading Remaining Time Before Each Operation

Illustrative code snippet for a service that already has `Budget`:

~~~java
long remaining = budget.remainingNanos();

if (remaining == 0L) {
    return CompletableFuture.failedFuture(
            new TimeoutException("deadline exceeded"));
}

return api.fetchAsync(
        request,
        Duration.ofNanos(remaining));
~~~

This is an **illustrative Java 17+ snippet**, where `api.fetchAsync` takes an application-defined timeout; it is not a required signature of a standard Java HTTP client.

**Important:** a client may require timeouts in milliseconds (or its own granularity). Unit conversion can truncate sub-millisecond values down to 0 and turn into "no timeout" if the API interprets 0 as infinite. Check the client contract and use safe conversion (e.g., rounding up to 1ms when sub-millisecond time remains) if appropriate, while never allowing a step to bypass the overall deadline.

### 10.3. Races Between Checking and Starting

After checking that 300ms remain, time still elapses before the actual request goes out. **This is a real race**, unsolvable by reading the clock once and treating it as immutable. Enforce deadlines inside the client/transport, ensure cancellation, and handle late responses per contract.

**A deadline is a tracking limit and action policy**, not magic that halts all CPU/I/O at an exact nanosecond.

## 11. A Compilable Deadline-Pipeline Example

The following example uses **two dependent steps**, deterministic results, a shared `Budget`, an externally supplied executor, and **copy().orTimeout(...)** for the observation path. It does not mock real network or I/O.

Save as **DeadlinePipelineDemo.java**:

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.LongSupplier;

public class DeadlinePipelineDemo {
    static final class Budget {
        private final long initialNanos;
        private final long startNanos;
        private final LongSupplier ticker;

        Budget(Duration timeout, LongSupplier ticker) {
            Objects.requireNonNull(timeout);
            this.ticker = Objects.requireNonNull(ticker);

            if (timeout.isNegative() || timeout.isZero()) {
                throw new IllegalArgumentException(
                        "timeout must be positive");
            }

            initialNanos = timeout.toNanos();
            startNanos = ticker.getAsLong();
        }

        long remainingNanos() {
            long elapsed = ticker.getAsLong() - startNanos;

            if (elapsed <= 0L) {
                return initialNanos;
            }

            return elapsed >= initialNanos
                    ? 0L
                    : initialNanos - elapsed;
        }
    }

    static CompletableFuture<Integer> loadAccountAsync(
            String accountId, Executor executor) {

        return CompletableFuture.supplyAsync(
                () -> accountId.length(),
                executor);
    }

    static CompletableFuture<String> loadSummaryAsync(
            int value, Executor executor) {

        return CompletableFuture.supplyAsync(
                () -> "SUMMARY-" + (value * 10),
                executor);
    }

    static CompletableFuture<String> run(
            String accountId,
            Budget budget,
            Executor executor) {

        if (budget.remainingNanos() == 0L) {
            return CompletableFuture.failedFuture(
                    new TimeoutException("deadline exceeded"));
        }

        CompletableFuture<String> workflow =
                loadAccountAsync(accountId, executor)
                        .thenCompose(value -> {
                            if (budget.remainingNanos() == 0L) {
                                return CompletableFuture.failedFuture(
                                        new TimeoutException(
                                                "deadline exceeded"));
                            }

                            return loadSummaryAsync(value, executor);
                        });

        long remaining = budget.remainingNanos();

        if (remaining == 0L) {
            return CompletableFuture.failedFuture(
                    new TimeoutException("deadline exceeded"));
        }

        return workflow.copy().orTimeout(
                remaining, TimeUnit.NANOSECONDS);
    }

    public static void main(String[] args) {
        ExecutorService executor =
                Executors.newFixedThreadPool(2);

        try {
            Budget budget = new Budget(
                    Duration.ofSeconds(5),
                    System::nanoTime);

            String result = run("user", budget, executor).join();

            System.out.println("result=" + result);
        } finally {
            executor.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 DeadlinePipelineDemo.java
java DeadlinePipelineDemo
~~~

**Stdout under normal execution within 5 seconds:**

~~~text
result=SUMMARY-40
~~~

**Testing note:** Because this program uses a real clock and real `ExecutorService`, stdout cannot be promised under extreme overload. If total work misses the 5-second mark, the program ends with `CompletionException` caused by `TimeoutException`. That is correct budget behavior, not a `thenCompose` bug. For deterministic unit tests, use a fake ticker and `CompletableFuture` driven via `complete(...)` as shown in other sections.

**Intentional demo limitations:**

- No real HTTP/DB, so it does not demonstrate transport timeouts or real request cancellation.
- **copy().orTimeout** sets a timeout on the result path; `supplyAsync` steps may keep running after timeout.
- Since `executor` was created in `main`, `main` is responsible for shutting it down.
- **Executor shutdown** does not mean immediate task cancellation; production shutdown requires `awaitTermination` with an explicit policy.

### 11.1. Why Use thenCompose?

**loadSummaryAsync** needs the result from **loadAccountAsync**, so `thenCompose` is the right choice. If the two steps were independent, you could launch both upfront and use `thenCombine`, while still enforcing the same overall budget.

## 12. Timeouts at Multiple Layers: One Place Is Not Enough

A real system has multiple layers:

~~~text
HTTP ingress deadline
       │
       ▼
Business service budget
       │
       ├── Database query timeout
       │
       ├── Downstream HTTP connect timeout
       │       └── Response/request timeout
       │
       ├── Async pipeline timeout view
       │
       └── Executor admission and queue wait budget
~~~

### 12.1. HTTP Timeout Categories

- **Connect timeout:** waiting to establish a connection.
- **Request/response timeout:** time for a single call or request lifecycle (API-dependent).
- **Read/socket timeout:** waiting for data at the transport layer, with library-specific semantics.
- **Overall deadline:** budget from request admission, including queueing and multiple downstream calls.

**Do not equate connect timeout with end-to-end request timeout.** A fast connection can still deliver a very slow response.

### 12.2. java.net.http.HttpClient (Java 11+)

**HttpClient.Builder.connectTimeout(Duration)** limits connection setup when a new connection must be established. **HttpRequest.Builder.timeout(Duration)** sets a timeout for the specific request.

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/api"))
        .timeout(Duration.ofMillis(700))
        .GET()
        .build();
~~~

This is a **configuration illustration snippet** requiring `java.net.URI`, `java.net.http.HttpClient`, `java.net.http.HttpRequest`, and `java.time.Duration`. No network call is made in this lesson.

**Client timeouts protect real I/O.** If the caller has only 250ms left, do not keep a fixed `request timeout=700ms`. Compute the effective timeout from the budget and per-step cap before building the request.

### 12.3. Database Timeouts

With JDBC, **Statement.setQueryTimeout(int seconds)** can request a query execution limit per driver/database, though granularity is in seconds and cancellation behavior depends on the driver. Other libraries/drivers provide their own timeout APIs.

Do not assume **CompletableFuture.orTimeout(300ms)** wrapping a blocking JDBC query automatically aborts the running query. When sub-second timeouts or reliable cancellation are needed, use appropriate driver/database APIs or server-side query governance.

### 12.4. Queue Wait Also Consumes Budget

A task waiting 400ms in an executor queue and then running for 300ms consumed 700ms total, even though in-task CPU time was only 300ms. If the deadline starts at request arrival, **queue wait time must count**.

**Setting a timeout only inside a task once it starts ignores queue wait**, letting requests breach SLA before execution even begins.

## 13. Executor, ExecutorService, and ThreadPoolExecutor

Abstraction levels:

| API | Role |
| --- | --- |
| **Executor** | Executes a `Runnable` via `execute` |
| **ExecutorService** | Adds `submit`, `shutdown`, `awaitTermination`, `Future` |
| **ThreadPoolExecutor** | Fine-grained core/max threads, queue, `keepAlive`, rejection |
| **ScheduledExecutorService** | Schedules tasks after a delay or periodically |
| **ForkJoinPool** | Pool optimized for divide-and-conquer tasks and work stealing |
| **Virtual-thread-per-task executor** | Creates a virtual thread per task, Java 21+ |

**An Executor does not necessarily spawn a new thread.** It may run directly on the calling thread, reuse a pool, or use another mechanism depending on implementation.

### 13.1. Relationship With CompletableFuture

~~~java
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(
                () -> 21,
                executor);
~~~

Illustrative snippet; `executor` is already declared.

**supplyAsync** submits the supplier to the executor. When a callback needs an explicit execution policy:

~~~java
CompletableFuture<Integer> result =
        future.thenApplyAsync(
                n -> n * 2,
                executor);
~~~

Non-Async **thenApply** may run inline on the thread completing the source, without promising the previous executor. **thenApplyAsync/thenComposeAsync(..., executor)** specifies where the callback executes per the Executor contract.

### 13.2. CompletableFuture commonPool

Async methods without an Executor on standard `CompletableFuture` typically use **ForkJoinPool.commonPool()**, subject to JDK-documented exceptions/fallbacks.

**Do not push large volumes of long-blocking I/O onto the common pool by default.** When many callbacks block, the pool can saturate or cause starvation. Choose an asynchronous client or an Executor suited to the workload.

## 14. A Clear Example of Executor Lifecycle

Save as **ExecutorLifecycleDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ExecutorLifecycleDemo {
    public static void main(String[] args)
            throws InterruptedException {

        ExecutorService executor =
                Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Integer> result =
                    CompletableFuture.supplyAsync(
                            () -> 21,
                            executor)
                            .thenApplyAsync(
                                    n -> n * 2,
                                    executor);

            System.out.println("answer=" + result.join());
        } finally {
            executor.shutdown();

            boolean stopped =
                    executor.awaitTermination(
                            2, TimeUnit.SECONDS);

            if (!stopped) {
                executor.shutdownNow();
            }

            System.out.println("terminated="
                    + executor.isTerminated());
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ExecutorLifecycleDemo.java
java ExecutorLifecycleDemo
~~~

**Stdout when no tasks remain stuck:**

~~~text
answer=42
terminated=true
~~~

**Explanation:**

1. The executor is created once for the workflow, not per callback.
2. Both stages intentionally use the same executor.
3. `join` in `main` is an intentional synchronous boundary; do not call `join` inside mappers.
4. Once `result` is known to be done, `main` calls `shutdown` to stop accepting new tasks.
5. **awaitTermination** waits for the pool to finish or time out; only on expiration does it fall back to `shutdownNow`.
6. In real systems, handle **InterruptedException** and tie shutdown to application lifecycle rather than creating a pool per request.

**Note:** This demo declares `throws InterruptedException` and does not show full shutdown handling if `main` itself is interrupted. The next section shows a production shutdown helper that handles interruption.

## 15. shutdown, awaitTermination, shutdownNow, and close

Key executor lifecycle states:

~~~text
RUNNING
   │ shutdown()
   ▼
SHUTDOWN: rejects new tasks, processes already-accepted tasks
   │ all tasks finish
   ▼
TERMINATED
~~~

**shutdownNow()** is an urgent attempt to cancel queued tasks and interrupt running tasks; **it does not guarantee every task stops immediately**, because code may ignore interrupts.

### 15.1. Graceful Shutdown Pattern With Timeout

~~~java
static void stopExecutor(
        ExecutorService pool,
        long graceSeconds) {

    pool.shutdown();

    try {
        if (!pool.awaitTermination(
                graceSeconds, TimeUnit.SECONDS)) {

            pool.shutdownNow();

            if (!pool.awaitTermination(
                    graceSeconds, TimeUnit.SECONDS)) {

                System.err.println(
                        "Executor did not terminate");
            }
        }
    } catch (InterruptedException ex) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

This is an **illustrative method** inside a class, requiring `ExecutorService` and `TimeUnit` imports.

**Why restore interrupt?** A thread interrupted during shutdown may carry an application cancellation signal. Restoring the interrupted flag keeps that signal visible to outer code. Never silently swallow `InterruptedException`.

### 15.2. ExecutorService.close() in Java 19+

Starting in **Java 19**, `ExecutorService` implements **AutoCloseable.close()**. On Java 21+, you can write:

~~~java
try (ExecutorService pool =
             Executors.newVirtualThreadPerTaskExecutor()) {

    // Submit and await tasks belonging to this pool's scope.
}
~~~

This is a **Java 21+ illustrative snippet** (virtual-thread executor), not a Java 17 example.

**close()** initiates an orderly shutdown and **waits for the executor to finish**. This is convenient for short-lived scopes where you want to await all tasks, yet **it is not "stop immediately without waiting"**. If tasks might hang and you need an upper bound of N seconds for shutdown, use **shutdown → awaitTermination → shutdownNow** with a controlled wait.

### 15.3. Who Owns the Executor?

- **Application-level singleton pool:** the application/container lifecycle owns shutdown; never shut it down after a single request.
- **Pool created locally for a scoped job:** the creator must close/shut it down.
- **Framework-provided executor:** follow the framework's ownership rules; never shut down a resource you do not own.
- **ForkJoinPool.commonPool():** do not treat it as an owned pool to shut down per request.

**Never create an ExecutorService per API call and forget to shut it down.** Threads and queues are managed resources.

## 16. Why Executors.newFixedThreadPool Is Not Fully "Bounded"

**Executors.newFixedThreadPool(n)** creates a pool with a fixed number of worker threads, yet uses an **unbounded queue** by API contract.

~~~java
ExecutorService pool =
        Executors.newFixedThreadPool(4);
~~~

This is an illustrative snippet.

Bounding worker count **does not mean bounding the queue**. If requests arrive faster than they complete, the queue can grow indefinitely, consuming memory and starting tasks after their deadlines have already expired.

### 16.1. Two Limits Are Required

1. **Concurrency limit:** how many tasks execute simultaneously.
2. **Queue/admission limit:** how many tasks are permitted to wait.

A design that caps threads while leaving an unbounded queue can produce **very high latency** under load. For services with SLAs, rejecting early (**fail fast**) is often better than accepting everything only to let requests expire in the queue.

## 17. ThreadPoolExecutor With Bounded Queue and AbortPolicy

You can construct an executor with:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,                     // corePoolSize
        4,                     // maximumPoolSize
        30L,                   // keepAliveTime
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(16),
        new ThreadPoolExecutor.AbortPolicy());
~~~

This is an **illustrative snippet** requiring imports from `java.util.concurrent`. These numbers show structure only, **not a fixed sizing recommendation for every application**.

When the pool and queue cannot accept another task, **AbortPolicy** throws **RejectedExecutionException**. Callers must choose an HTTP error response, backpressure, fallback, or controlled retry policy.

### 17.1. Common RejectedExecutionHandler Policies

| Policy | Behavior | Warning |
| --- | --- | --- |
| **AbortPolicy** | Throws `RejectedExecutionException` | Explicit, suits fail-fast when callers handle it |
| **CallerRunsPolicy** | Caller runs the task itself while executor is active | Can block request threads or event loops |
| **DiscardPolicy** | Silently drops the task | Easily loses work and leaves futures waiting forever |
| **DiscardOldestPolicy** | Drops the oldest queued task and retries | Can drop older requests; unsuitable when processing guarantees matter |

**Do not pick DiscardPolicy to "optimize" a service that must return a result per request**; dropping a `Runnable` without completing its associated future can leave callers waiting indefinitely. For side-effecting tasks, silent discard can also break business integrity.

### 17.2. Deterministic Rejection Test Example

Save as **BoundedExecutorDemo.java**:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class BoundedExecutorDemo {
    public static void main(String[] args)
            throws InterruptedException {

        ThreadPoolExecutor pool = new ThreadPoolExecutor(
                1,
                1,
                0L,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(1),
                new ThreadPoolExecutor.AbortPolicy());

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            pool.execute(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            started.await();

            // Worker is busy; one Runnable waits in the queue.
            pool.execute(() -> {});

            try {
                // Worker busy and queue full.
                pool.execute(() -> {});
            } catch (RejectedExecutionException ex) {
                System.out.println("rejected=true");
            }

            System.out.println("queueSize="
                    + pool.getQueue().size());
        } finally {
            release.countDown();
            pool.shutdown();
            System.out.println("terminated="
                    + pool.awaitTermination(
                            2, TimeUnit.SECONDS));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 BoundedExecutorDemo.java
java BoundedExecutorDemo
~~~

**Stdout when the worker responds normally:**

~~~text
rejected=true
queueSize=1
terminated=true
~~~

**Explanation:**

- The pool has one worker and a queue capacity of one.
- **started.await()** guarantees the worker started and is waiting on `release`.
- The second task fills the queue.
- The third task is rejected under `AbortPolicy`.
- `finally` releases the latch and performs `shutdown`/`awaitTermination`.

**Production note:** Do not use a tiny pool configuration like this by default. This tests the admission mechanism. In real services, configure based on throughput, wait time, core count, blocking ratio, queue size, memory, and SLA.

## 18. Executor and Deadline Must Be Designed Together

Consider a task with a 300ms budget that spends 500ms waiting in the queue. By the time the task starts, its budget is already gone.

**How to handle this:**

- Measure the deadline from **request entry into the system**, not when a worker picks it up.
- Check `remaining` **before submitting**.
- Re-check `remaining` **as soon as the task starts**, if the task supports failing fast.
- Use bounded queues/concurrency to avoid queuing hopeless work.
- Pass effective timeouts down to I/O clients or databases.
- When an executor rejects a task, return a policy-driven **overload/retryable response**, rather than confusing it with a downstream timeout.
- Avoid automatic retries that refill queues and worsen delays.

### 18.1. Example Checking Budget Inside the Worker

~~~java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> {
            if (budget.remainingNanos() == 0L) {
                throw new CompletionException(
                        new TimeoutException(
                                "budget expired before start"));
            }

            return performWork();
        }, executor);
~~~

This is an **illustrative snippet** requiring `budget`, `executor`, `performWork`, and `CompletionException`/`TimeoutException` imports.

**This alone is not enough:** If `performWork()` blocks without a timeout, it can still overrun the budget. Checking before start **is only one layer of defense**.

## 19. Virtual Threads in Java 21+

**Virtual threads** were finalized in Java 21. For many blocking-I/O tasks following a thread-per-request model, virtual threads eliminate the cost of dedicating an OS platform thread to every task waiting on I/O.

Modern factory:

~~~java
ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor();
~~~

**From Java 21 onward**, each submitted task creates a new virtual thread. This executor **does not bound the number of created virtual threads**, per the API documentation.

**Do not assume virtual threads give infinite parallel CPU or remove database connection limits, HTTP connection limits, API rate limits, or memory constraints.** Creating unbounded requests can still overload downstream systems.

### 19.1. Complete Example for Java 21+

Save as **VirtualThreadExecutorDemo.java**:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadExecutorDemo {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<Boolean> result =
                    executor.submit(() ->
                            Thread.currentThread().isVirtual());

            System.out.println("virtual=" + result.get());
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 VirtualThreadExecutorDemo.java
java VirtualThreadExecutorDemo
~~~

**Stdout on Java 21+:**

~~~text
virtual=true
~~~

**Explanation:**

- `newVirtualThreadPerTaskExecutor` creates a virtual thread for the task.
- `get()` in `main` is the result-waiting boundary.
- `ExecutorService.close()` upon exiting try-with-resources shuts down and waits for tasks to finish.
- **This does not run on Java 17** because the virtual-thread factory does not exist there.

### 19.2. Virtual Threads Do Not Replace Admission Control

When using virtual threads, designs should still control concurrency **at downstream call boundaries**, e.g., via:

- A **Semaphore** bounding concurrent DB/API calls.
- Connection pool / HTTP request limits.
- Per-tenant or per-route rate limiting.
- Bounded work queues or service-level admission control.
- Timeouts and deadlines propagated into every request.

**Do not rely only on a semaphore inside each virtual thread if the system already spawned millions of threads waiting to acquire it**: they still consume resources. You may need bounds **before submission** or proper admission control.

### 19.3. CPU-Bound vs. Blocking I/O

- **CPU-bound:** core count remains the physical ceiling; virtual threads do not add CPU cores.
- **I/O-bound with virtual-thread-friendly blocking APIs:** virtual threads often yield clearer sequential code at high concurrency.
- **Non-blocking I/O:** `CompletableFuture`/async APIs still fit when pipelines, composition, or non-blocking stacks are already in use.
- **Per-task executors:** still require clear ownership and lifecycle shutdown; never create and forget.

**You are not forced to rewrite every CompletableFuture into virtual threads.** Pick the model matching your stack, libraries, testability, telemetry, and concurrency needs.

## 20. Structured Concurrency Status as of Java SE 27

**StructuredTaskScope** appears in modern JDKs as a model grouping subtasks into a lifecycle-scoped unit supporting result waiting, cancellation, and timeout configuration in preview APIs.

**As of Java SE 27, StructuredTaskScope remains a PREVIEW API**, according to Oracle JDK 27 documentation. Programs using it must enable preview features, and API contracts can change between JDK releases.

Because this lesson focuses on knowledge that **still applies today without relying on outdated or unstable practices**:

- It introduces the **concept of structured concurrency** as an evolving option rather than calling it a stable API.
- It **does not** present preview snippets whose signatures changed across Java 21–27 as default Java 17 patterns.
- For production applications needing stable, broadly compatible APIs, use **ExecutorService**, **Future/CompletableFuture**, client cancellation/timeouts, and explicit lifecycles.
- If a project intentionally adopts JDK preview features, follow **only the exact JDK version in use** and its matching preview docs.

**Avoid outdated tutorials** referencing constructor/method names of `StructuredTaskScope` from earlier preview rounds: its API signatures changed; never copy examples without verifying against your JDK version.

## 21. ScheduledExecutorService and delayedExecutor Are Not Timeouts

A task set to "run after 5 seconds" is not equivalent to "this task has a 5-second deadline".

### 21.1. ScheduledExecutorService

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> scheduled =
        scheduler.schedule(
                () -> doSomething(),
                5,
                TimeUnit.SECONDS);
~~~

This is an **illustrative snippet**; `doSomething` must be defined.

- The scheduler is asked to **start** the `Runnable` after a delay.
- `ScheduledFuture` represents the scheduled task.
- **scheduled.cancel(...)** can cancel a future run before it starts or send an interrupt where appropriate.
- It does not bound **execution duration** of `doSomething` once started.
- The scheduler must be **shut down** by its owning component.

### 21.2. Complete Example: Cancelling an Unstarted Scheduled Task

Save as **ScheduledTaskDemo.java**:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public class ScheduledTaskDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        try {
            ScheduledFuture<?> task = scheduler.schedule(
                    () -> System.out.println("SHOULD_NOT_RUN"),
                    10,
                    TimeUnit.DAYS);

            System.out.println("cancelled="
                    + task.cancel(false));
        } finally {
            scheduler.shutdownNow();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ScheduledTaskDemo.java
java ScheduledTaskDemo
~~~

**Stdout:**

~~~text
cancelled=true
~~~

**Explanation:** The task is scheduled far in the future, so the example cancels it before its scheduled time without sleeping. This illustrates **scheduled cancellation**, not an execution deadline.

### 21.3. CompletableFuture.delayedExecutor

~~~java
Executor delayed = CompletableFuture.delayedExecutor(
        500,
        TimeUnit.MILLISECONDS,
        baseExecutor);
~~~

This is an **illustrative snippet**; `baseExecutor` must be declared.

The factory returns an **Executor** that forwards tasks to `baseExecutor` after a delay. It **does not** turn a task into a deadline-bounded future, does not guarantee the task completes within 500ms, and does not replace shutting down `baseExecutor`.

### 21.4. Clock.fixed Does Not Drive Schedulers

A fixed `Clock` tests logic using **Instant.now(clock)**, yet **does not trigger `ScheduledExecutorService`** or real-time `CompletableFuture` timers. To test scheduled execution without sleeping, use a **fake scheduler / controllable executor / framework test clock**, not `Clock.fixed` alone.

## 22. Practical Cancellation and InterruptedException

**CompletableFuture.cancel(...)** gives the future itself cancelled state. By `CompletableFuture`'s contract, **mayInterruptIfRunning** does not guarantee interrupting running work as some other `Future` implementations do.

Meanwhile, for a **Future** created via `ExecutorService.submit`, `cancel(true)` typically attempts to interrupt the running thread per implementation contract; the task must **cooperatively check interrupts**, and there is no guarantee external side effects are rolled back.

### 22.1. Explicit Cancellation Layers

~~~text
Caller no longer needs result
              │
              ▼
Cancel future / response view
              │
              ├── Abort HTTP request if client supports it
              ├── Cancel database statement if driver supports it
              ├── Skip submitting unstarted steps
              ├── Signal interrupt to eligible tasks
              └── Record uncertain state of remote side effects
~~~

**Do not treat cancel as a transaction rollback.** An order command may have been processed by the server even if the client timed out or cancelled.

### 22.2. Handling InterruptedException

A blocking task using interrupt-aware APIs:

~~~java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

This is **illustrative code** assuming `blockingOperation()` declares `throws InterruptedException`.

When catching `InterruptedException` without rethrowing it, usually **restore the interrupted flag** so outer callers or frameworks observe the cancellation signal. Never swallow the interrupt and continue an infinite loop.

**Never call `Thread.stop()`** or unsafe forced thread termination. Use cooperative cancellation and resource limits at the right layer.

## 23. Error Handling: Timeouts, Rejections, Cancellations, and Remote Failures

These errors are not identical:

| State | Meaning | Handling hint |
| --- | --- | --- |
| **TimeoutException** | No result within wait limit | Decide fallback, safe retry, record timeout |
| **RejectedExecutionException** | Executor cannot accept more tasks | Fail fast, backpressure, overload response |
| **CancellationException** | Future/task cancelled | Distinguish caller cancel from system failure |
| **ExecutionException** | `Future.get` hit exceptional completion | Inspect cause |
| **CompletionException** | `join` or stage encountered exceptional completion | Inspect cause; do not log only the wrapper |
| **InterruptedException** | Waiting thread was interrupted | Restore flag or propagate |
| **I/O/client exception** | Specific network/DB/remote failure | Policy per retryability/idempotency |

**Never catch all `Throwable` and return `"success=false"` without a reason**, which erases the distinction between client timeouts, overload, and data errors.

### 23.1. Classifying Errors at API Boundaries

A system should standardize:

- Deadline expired → return timeout status matching protocol/framework.
- Executor overloaded → signal overload; usually **do not** requeue onto the same full queue.
- Caller cancelled → avoid sending unnecessary responses while still cleaning up.
- Remote may have received request when client timed out → avoid asserting the action never ran.
- Retry → must use idempotency or explicit policies for side effects.

**Never treat TimeoutException as proof that a transaction did not execute.**

## 24. Retries Share the Same Deadline, Without Granting Fresh Budgets

Suppose up to three retries for a downstream API. If each retry gets **`timeout=1 second`**, one request can exceed 3 seconds, not counting backoff.

Right design:

~~~text
remainingTotal = initialBudget - elapsed

for each attempt:
    if remainingTotal == 0 → stop
    attemptTimeout = min(remainingTotal, perAttemptCap)
    execute attempt with effective timeout
    if error is retryable and budget remains:
        backoff must fit within remainingTotal
        recompute remainingTotal
        retry if safe
~~~

**Never retry unconditionally** for payments, order creation, or external state mutations. Idempotency keys, transaction semantics, and handling "unknown outcome" errors may be required.

### 24.1. Backoff Consumes Budget

If 100ms remain and backoff suggests 200ms, do not sleep 200ms and then retry as if time remained.

**In async code, avoid `Thread.sleep` for backoff** on valuable threads. Use a scheduler/timer or `delayedExecutor` properly, and re-check the deadline after backoff ends.

### 24.2. Budgets Do Not Need Equal Splits

Three steps do not need one-third of the time each. You can specify:

- A capped at 150ms.
- B capped at 500ms.
- C gets whatever remains.
- Every cap is still bounded by **remaining overall budget**.

This policy is latency design, not default `CompletableFuture` behavior.

## 25. Timeouts Must Account for Queueing and Remote Latency

For the whole task, total latency includes:

~~~text
Total elapsed
  = time waiting in admission/queue
  + time executing callbacks
  + remote network/DB latency
  + retries/backoff
  + response serialization/cleanup
~~~

Measuring only time inside the supplier while ignoring queueing and retries misses user-facing latency.

**Suggested metrics:**

- **request_duration** (from ingress to response).
- **deadline_remaining_at_start** per step.
- **executor_active_threads**, **queue_depth**, **rejected_tasks**.
- **timeouts_total** by stage/remote client.
- **cancel_attempts / cancellations_confirmed** where client supports it.
- **retry_count** and **retry_budget_consumed**.
- **dependency latency histogram**.

**Never embed PII or secrets in metric names or logs.** Use route, stage, error category, and correlation IDs per security policy.

## 26. Thread Context, Transactions, and Resource Cleanup

Callbacks in `CompletableFuture` may run on a different thread than the request-creating thread. Never assume **ThreadLocal**, logging MDC, security context, or transaction context flows across all stages automatically.

~~~java
CompletableFuture<String> result =
        future.thenComposeAsync(
                value -> client.fetchAsync(value),
                executor);
~~~

This is an **illustrative snippet**.

If the client needs headers, `requestId`, or security context, **pass them explicitly** or use tested framework context propagation. Do not rely on implicit `ThreadLocal` when callbacks run on another executor.

**Resource management:** If a task opens connections, streams, or files, use `finally`/try-with-resources inside the task or client API itself. A cancelled future does not automatically run cleanup for resources allocated by a supplier.

## 27. CompletableFuture and Backpressure Limits

**thenCompose**, **thenCombine**, and **allOf** do not bound in-flight requests or futures. A 100,000-item fan-out can spawn 100,000 tasks/HTTP calls immediately if code launches them all at once.

Define explicitly:

1. **Admission:** should new work be accepted under high load?
2. **Concurrency cap:** maximum concurrent requests per dependency?
3. **Queue limit:** wait in line or reject early?
4. **Deadline:** does the work still have valid time to run?
5. **Cancellation:** when a caller gives up, how much resource usage can be stopped?
6. **Failure isolation:** can one slow dependency starve every thread?
7. **Observability:** can you tell whether slowness comes from queues, CPU, HTTP, or database?

This cannot be fixed merely by enlarging the thread pool. A bigger pool increases concurrency against an already-overloaded downstream and can worsen outages.

### 27.1. Per-Dependency Bulkheads

When two upstreams/downstreams have different reliability profiles, use:

- Separate executors tailored to each workload type.
- Semaphores capping concurrency to a single dependency.
- Separate connection pools and retry policies.
- One shared overall request deadline.

Isolating resources by dependency prevents one failing system from filling the queue for unrelated tasks, while balancing thread/memory overhead.

## 28. Testing Deadlines and Executors Without Sleep

Business-logic unit tests should use:

- **Fake monotonic ticker** like `AtomicLong`/`LongSupplier`.
- Incomplete **CompletableFuture** instances; drive ordering deterministically via **complete/completeExceptionally**.
- **Clock.fixed** for UTC `Instant`/TTL deadlines.
- **Direct executor** like **Runnable::run** to run callbacks synchronously when appropriate, recognizing it does not test real scheduling.
- Small **bounded executors** and **CountDownLatch** when verifying rejection or queueing.
- **Fake schedulers** when testing scheduled runs; `Clock.fixed` does not trigger scheduled tasks.
- **Timeout=0** to test future timeout contracts without waiting in real time.
- Integration tests with finite timeouts and managed teardown when genuinely verifying timers.

**Do not use `Thread.sleep` hoping "after 20ms the task must have run"**, because CI may run slower.

### 28.1. Two Testing Levels

**Logic unit tests:**

- 500ms budget, fake ticker advances 200ms → 300ms left.
- Advance to 500ms → expired.
- Deadline 0 → do not submit new work.
- Copy's timeout does not complete the original.
- Rejection when pool/queue is full.
- Dependent callback runs only after upstream data completes.

**Integration tests:**

- HTTP/DB client transport timeouts actually fire.
- Cancelled requests issue cancellation/abort per contract.
- Executor shutdown on deployment waits or force-stops within limits.
- Metrics and error mapping are accurate.
- Real downstream deadline propagation.
- System stability when queues grow under load.

Fake unit tests cannot prove remote resources were cancelled; pair them with integration or contract tests.

## 29. A Test Separating Timeout View from Source Work

Section 9's example showed:

~~~text
source pending
   ├── copy() ── orTimeout(0) ──► TimeoutException
   │
   └── original stays pending
                  └── complete("LATE") succeeds
~~~

**This matters in caching/refresh systems.** Multiple callers may await a shared future. If caller A has a 100ms deadline and B has a 1s deadline, calling **source.orTimeout(100ms)** can time out `source` for both; using **source.copy().orTimeout(...)** separates wait outcomes among callers.

However, if caller B also needs to cancel underlying work when nobody wants it anymore, a separate **shared-operation lifecycle** is needed to track subscriber counts or abort policies. **copy does not provide ref-counted cancellation.**

## 30. Error-Handling Practice

A pipeline can attach handlers:

~~~java
CompletableFuture<String> result =
        fetchUserAsync(userId)
                .thenCompose(this::fetchSummaryAsync)
                .exceptionally(error -> "unavailable");
~~~

This is an illustrative snippet inside a class with matching methods.

**Use `exceptionally` to return a fallback when policy allows it**, not to hide every system error. If you only need logging, use **whenComplete**. If you need to process both success and failure, use **handle**.

**TimeoutException** is often the cause inside `CompletionException` when calling `join` on an exceptionally completed future. Never route solely on exception messages; classify by exception type or application error codes.

### 30.1. Do Not Retry When the Executor Rejected Due to Overload

If a task hits **RejectedExecutionException**, immediately retrying into the same queue is usually futile and can trigger a retry cascade.

Options:

- Return an appropriate overload response.
- Apply short backoff still within the budget.
- Shed ingress concurrency.
- Use a different bulkhead if a designed fallback exists.

Never retry in an infinite loop.

## 31. Common Mistakes

### Mistake 1 — Re-granting the Full Timeout at Every Step

~~~text
A: 1s timeout
B: 1s timeout
C: 1s timeout
~~~

If the total deadline is 1s, this violates the contract. Pass the **remaining budget**.

### Mistake 2 — Using Instant.now to Measure Request Elapsed Time

Wall clocks can jump; use **System.nanoTime** for local elapsed time, **Instant/Clock** for timestamps and absolute deadlines.

### Mistake 3 — Comparing nanoTime via start+timeout

Can overflow because `nanoTime`'s origin is arbitrary. Prefer **now-start >= timeoutNanos**.

### Mistake 4 — Sending nanoTime Across Services

`nanoTime` origins are valid only inside one JVM. Pass remaining `Duration` or an `Instant` deadline via an explicit protocol.

### Mistake 5 — Calling source.orTimeout Expecting a Private View

`orTimeout` returns **the source itself**; it can time out other callers. Use **source.copy().orTimeout** for an isolated view.

### Mistake 6 — Treating completeOnTimeout as a Real Remote Result

The fallback is an application-supplied value. Underlying work may still be running or have caused side effects.

### Mistake 7 — Thinking Future.get(timeout) Cancels the Task

`get` timeout only bounds that wait call. It does not auto-cancel the future.

### Mistake 8 — Putting Timeouts on Futures Without I/O Timeouts

An HTTP/DB call can keep holding connections or threads. Configure transport timeouts and cancellation properly.

### Mistake 9 — Calling cancel(true) Assuming Every Thread Was Interrupted

`CompletableFuture.cancel` does not guarantee interrupting running work. Understand the concrete `Future`/`Executor` type.

### Mistake 10 — Using Executors.newFixedThreadPool Thinking the Queue Is Bounded

Fixed thread count does not mean bounded queue. Design admission with bounded queues and concurrency.

### Mistake 11 — Using CallerRunsPolicy on an Event Loop Without Evaluating Impact

This policy can force the caller thread to run blocking work, spiking latency or stalling the event loop.

### Mistake 12 — Using DiscardPolicy for Tasks That Must Return Results

Can silently drop tasks and leave business futures incomplete forever.

### Mistake 13 — Creating an ExecutorService Per Request Without Shutdown

Leaks threads/queues and memory. Pools usually need application-level lifecycles.

### Mistake 14 — Calling shutdownNow and Assuming Everything Stopped

`shutdownNow` is best-effort interruption; unresponsive tasks can continue. Await, log, and define an expiration policy.

### Mistake 15 — Using ExecutorService.close Thinking It Never Blocks

`close` waits for the executor to finish. To cap shutdown time, use `shutdown`/`awaitTermination`.

### Mistake 16 — Using Virtual Threads for Unbounded CPU-Bound Work

Virtual threads do not add CPU cores or eliminate queue/connection limits. Bound concurrency per resource.

### Mistake 17 — Treating StructuredTaskScope as Stable on Java SE 27

It remains a **preview API**; do not rely on it without enabling preview features.

### Mistake 18 — Using Clock.fixed Expecting ScheduledExecutorService to Fire

`Clock` only controls application time reads; it does not drive timers.

### Mistake 19 — Using Thread.sleep in Deadline Unit Tests

Tests become slow and flaky. Use fake tickers, incomplete `CompletableFuture`s, and latches where appropriate.

### Mistake 20 — Treating Timeout as Proof a Transaction Never Happened

Remote may have processed it despite client timeout; use idempotency and reconciliation.

### Mistake 21 — Retrying Without Subtracting Backoff from the Budget

Backoff and queue wait also consume the overall deadline.

### Mistake 22 — Leaving RejectedExecutionException Unhandled

Can leave requests unclassified or trigger cascading failures. Define an explicit overload policy.

### Mistake 23 — Not Re-Checking Budget When a Task Starts After Queueing

An already-expired task can run needlessly if checked only before submission.

### Mistake 24 — Catching InterruptedException and Continuing Normally

Can break shutdown/cancellation. Restore the flag or propagate per contract.

### Mistake 25 — Passing Timeout 0 Without Reading the Client Contract

Some clients interpret 0 as "infinite timeout" instead of immediate timeout. Know the API and prevent rounding down to 0 from silently disabling timeouts.

### Mistake 26 — Measuring Only Executor Execution Time Instead of Total Latency

Omits queue wait, retries, serialization, and cleanup; real SLAs can be breached.

### Mistake 27 — Submitting Async Work Assuming MDC/ThreadLocal Auto-Propagates

Callbacks may run on different threads; pass context explicitly or use tested framework propagation.

### Mistake 28 — Ignoring Open Resources on Timeout

Future completion does not close HTTP response bodies, streams, DB statements, or custom resources; manage them at the right layer.

### Mistake 29 — Thinking More Threads Automatically Fix Overload

Raising concurrency can further choke the DB/API. Monitor queues, latency, and reject early.

### Mistake 30 — Confusing Request Deadlines With Data TTL

TTL is business data validity, whereas a request deadline is a processing limit; both may use `Duration` without sharing meaning.

## 32. Production Design Checklist

Before shipping an async pipeline to production, verify:

1. **Deadline created once** at ingress.
2. **Remaining budget** computed from a monotonic ticker internally.
3. **Never reset full timeout** per stage/retry.
4. Transport/client timeouts never exceed remaining budget or per-step caps.
5. Policies defined for **budget=0**, negative values, and overly large `Duration`s.
6. **Timeout copy/view** used when shared futures must not be mutated.
7. **Future timeout not treated as remote cancellation**.
8. Cancellation, idempotency, and reconciliation strategies in place.
9. Clear **ownership/lifecycle** for every Executor.
10. **Shutdown** verified with `awaitTermination` and a plan for non-cooperative tasks.
11. Queues or admission cannot grow without bound.
12. **RejectedExecutionException** mapped to an overload policy.
13. Pools do not mix blocking work and CPU-heavy work uncontrollably.
14. Virtual threads, if used, have **admission/concurrency caps**.
15. Preview structured concurrency is not accidentally treated as a stable API.
16. Scheduled tasks have dedicated schedulers and cancellation.
17. Logs/metrics distinguish deadlines, timeouts, rejections, and cancellations.
18. Retries and backoff share the **same initial budget**.
19. Thread context and resources are propagated/closed properly.
20. Unit tests do not rely on `Thread.sleep` or the system clock.
21. Integration tests verify real HTTP/DB client timeouts.
22. Cross-service deadline formats specify units and clock-skew policies.
23. Tail latencies p95/p99 and queue depths are monitored.
24. Never report "success" when a side-effecting operation timed out with unknown outcome.

## 33. Practice Exercises

### Exercise 1 — Fixing a Resetting Deadline

A request has an 800ms total timeout, and steps A, B, and C are each called with an 800ms timeout. Redesign using a single `Budget`, explaining why B and C cannot each receive another 800ms after A already spent 350ms.

### Exercise 2 — Using a Monotonic Ticker

Write a `Budget` taking `Duration` and `LongSupplier` in its constructor. Test with `AtomicLong`: start at 700ms, advance 200ms, advance another 500ms. Do not use sleep.

### Exercise 3 — Distinguishing get and orTimeout

Given an incomplete `CompletableFuture`, call `get(0, TimeUnit.MILLISECONDS)` and check `isDone`; next, create another future and call `orTimeout(0, ...)`. Compare their states.

### Exercise 4 — Shared Future

One source future is observed by two callers. Caller A wants a 100ms timeout and B wants 900ms. Describe why **source.orTimeout(100ms)** is dangerous and how to create an isolated view.

### Exercise 5 — ExecutorService Lifecycle

Create a fixed pool of 2 workers. Submit a few tasks, collect results, shut down, and call `awaitTermination`. Explain why shutdown belongs in `finally` or a lifecycle callback.

### Exercise 6 — Bounded Queue

Create a `ThreadPoolExecutor` with 1 worker and queue size 1. Use `CountDownLatch` to keep the worker busy, submit two more tasks, and observe `RejectedExecutionException`. Ensure cleanup in `finally`.

### Exercise 7 — Virtual Threads

On Java 21+, use `newVirtualThreadPerTaskExecutor` and check `isVirtual`. Design an additional concurrency limit when calling a DB pool with 10 connections.

### Exercise 8 — Cancelling an HTTP Request

Put `CompletableFuture.orTimeout` around an HTTP request. Explain why the wrapper timeout is insufficient and how to use the HTTP client's cancellation/abort mechanism.

### Exercise 9 — Retry With a Deadline

A request has 200ms left; the first call fails after 80ms and backoff is 100ms. How much time remains for the retry before subtracting overhead? If too little time remains to complete usefully, what should you do?

### Exercise 10 — Scheduled Task Is Not a Deadline

Use `ScheduledExecutorService.schedule` with a 10-day delay, cancel the `ScheduledFuture` immediately, and verify the task did not run without sleeping. Explain why `schedule` does not bound how long a started task runs.

## 34. Self-Check Questions

**Q1.** How does a deadline differ from a single stage's timeout?

**Q2.** Do three stages each with a 1s timeout guarantee the overall request stays under 1s?

**Q3.** Why is `System.nanoTime` better suited to elapsed-time measurement than `Instant.now`?

**Q4.** Can you send raw `nanoTime` numbers from JVM A to JVM B to compare?

**Q5.** Should you compare `nanoTime` via `now-start` or `now >= start+timeout`?

**Q6.** Does `Future.get(timeout)` complete the original future exceptionally?

**Q7.** Does `CompletableFuture.orTimeout` return a new future or the receiving object itself?

**Q8.** Can `completeOnTimeout` stop a remote operation?

**Q9.** To give one caller an isolated timeout on a shared future, what can you do?

**Q10.** Does putting a timeout on a future automatically abort a running database query?

**Q11.** How do transport timeouts relate to the overall deadline?

**Q12.** Does queue wait count toward the request deadline?

**Q13.** Does `Executors.newFixedThreadPool` bound the queue?

**Q14.** What does `ThreadPoolExecutor.AbortPolicy` do when a task is rejected?

**Q15.** What risk does `CallerRunsPolicy` pose for an event loop?

**Q16.** Does `shutdown()` terminate all tasks immediately?

**Q17.** Does `shutdownNow` guarantee every task has stopped?

**Q18.** Does `ExecutorService.close()` wait for tasks to finish?

**Q19.** Which Java version added `close()`?

**Q20.** Which Java version added `newVirtualThreadPerTaskExecutor`?

**Q21.** Do virtual threads eliminate the need to limit DB connections?

**Q22.** Is `StructuredTaskScope` in Java SE 27 a stable API yet?

**Q23.** Does `Clock.fixed` make `ScheduledExecutorService` run after simulated time?

**Q24.** Does a timeout prove the server did not execute a payment?

**Q25.** Should retries and backoff use a fresh budget or the original budget?

**Q26.** Does `CompletableFuture.cancel(true)` guarantee interrupting a `supplyAsync` task?

**Q27.** When a task waits in a queue until the deadline expires, what should you check?

**Q28.** When shutting down and catching `InterruptedException`, what should you do with the interrupted flag?

**Q29.** Why are `queue_depth` and `rejected_tasks` metrics needed?

**Q30.** What properties make a deadline test deterministic and fast?

### Answers

1. **Deadline** is the limit for the whole request, while **timeout** bounds a single operation or wait.
2. **No.** Re-granting time at each step lets total time approach 3s or more.
3. **`nanoTime`** measures elapsed time inside the JVM, independent of wall-clock/UTC adjustments.
4. **No.** Values have arbitrary per-JVM origins that do not align between JVMs.
5. Use **`System.nanoTime()-start >= timeoutNanos`** per API guidance to avoid addition overflow issues.
6. **No.** It only throws `TimeoutException` for that wait call.
7. **That `CompletableFuture` itself**.
8. **No.** It only completes the future with a fallback; remote work may continue.
9. **`source.copy().orTimeout(...)`** to isolate an observation branch, paired with cancellation policy where needed.
10. **No.** Client or driver timeouts/cancellation are required.
11. Effective per-step timeouts must not exceed remaining overall budget; understand actual client semantics.
12. **Yes**, if the deadline starts at request ingress.
13. **No.** Fixed thread pools use an unbounded queue.
14. Throws **`RejectedExecutionException`**.
15. It can force the caller to run the task and block the event loop or request thread.
16. **No.** `shutdown` rejects new tasks while letting already-submitted tasks finish.
17. **No.** It attempts to cancel pending tasks and interrupt running ones without forcing uncooperative tasks.
18. **Yes**; `close` performs an orderly shutdown and waits.
19. **Java 19**.
20. **Java 21**.
21. **No.** DB connection pools and rate limits remain real constraints.
22. **No**; `StructuredTaskScope` is still a **preview API** in Java SE 27.
23. **No.** `Clock.fixed` does not drive schedulers or timers.
24. **No.** Remote side effects may have happened even if the response timed out.
25. **The same initial budget**, subtracting time spent by attempts and backoff.
26. **Not guaranteed** by `CompletableFuture`; transport/tasks need dedicated cancellation mechanisms.
27. Check **remaining** as soon as the task starts and fail fast if expired, while bounding the queue.
28. **Restore the flag** via `Thread.currentThread().interrupt()` or propagate per contract.
29. They distinguish congestion/overload from remote errors and give early warning before latency spikes.
30. **Fake tickers/Clocks, incomplete `CompletableFuture`s driven by `complete`, bounded executors/latches**, without sleep.

## 35. Summary

**Deadlines, timeouts, and executors must be designed as a unified system.** A single `orTimeout` call is not enough to ensure every part of a request stops on time without overloading the system.

Core principles:

- **Create one deadline/budget at the request boundary** and pass remaining time through every stage and retry.
- **Use `System.nanoTime` for elapsed time inside the JVM**, never treating `nanoTime` as an epoch timestamp or sending it to another JVM.
- **`Future.get(timeout)` bounds only the wait; `orTimeout/completeOnTimeout` complete the receiving future itself.**
- **`copy().orTimeout` separates a timeout view from a shared source future**, without automatically stopping I/O.
- Configure **transport timeouts/cancellation** on HTTP/DB clients, not just `CompletableFuture` wrappers.
- Never reset timeouts at every step; queueing, retries, backoff, and serialization all consume the total budget.
- **Every `ExecutorService` must have an owner and lifecycle**: `shutdown`, `awaitTermination`, and a plan for `shutdownNow`.
- **Fixed thread pools do not bound queues**; use bounded admission and handle `RejectedExecutionException`.
- **Virtual threads (Java 21+)** help with blocking I/O without creating infinite resources; concurrency limits are still required.
- **`StructuredTaskScope` in Java SE 27 remains preview**, so do not put it in stable Java 17+ examples.
- **Test with manually controlled futures, fake tickers, and latches**, not `Thread.sleep`.
- **Timeouts do not prove remote work never completed**; critical side effects require proper retries, idempotency, and reconciliation.

### Currently Applicable Official Oracle Documentation

- [CompletableFuture — Java SE 27: orTimeout, completeOnTimeout, copy, delayedExecutor, cancellation](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [ExecutorService — Java SE 27: shutdown, awaitTermination, shutdownNow, close](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Executors — Java SE 27: newFixedThreadPool, newVirtualThreadPerTaskExecutor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html)
- [ThreadPoolExecutor — Java SE 27: bounded queues, pool sizing, rejection policies](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [System.nanoTime — Java SE 27: elapsed-time and timeout comparison](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html)
- [ScheduledExecutorService — Java SE 27: scheduling and scheduled futures](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html)
- [java.net.http.HttpClient — Java SE 27: connection and request timeouts](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html)
- [java.net.http.HttpRequest — Java SE 27: per-request timeouts](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.html)
- [StructuredTaskScope — Java SE 27: PREVIEW, not a stable API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
