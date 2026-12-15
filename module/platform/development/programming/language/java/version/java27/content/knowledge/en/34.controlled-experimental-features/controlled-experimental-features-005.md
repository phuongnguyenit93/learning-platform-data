# Evaluating Structured Concurrency by Target JDK Status and API — Java 27

**Structured Concurrency** is a way of organizing related concurrent tasks into a group with a **lifetime bounded by a source-code scope** (*scope*). When a request needs to perform two or more subtasks and combine their results, this model makes parent–child relationships explicit, unifies waiting, error propagation, and cancellation requests, and improves observability of related tasks.

In **Java SE 27**, Structured Concurrency is in its **Seventh Preview (JEP 533)**, **not yet a permanent feature**. The current API belongs to package `java.util.concurrent`, centered on `StructuredTaskScope` and `StructuredTaskScope.Joiner`. To use it in JDK 27, an application must explicitly enable preview at compile time and runtime. The API may still change or be removed in a future JDK.

This lesson belongs to the **Controlled Experimental Features** chapter in the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** program. The goal is not merely learning syntax, but **knowing how to verify the target JDK's status, select the version-appropriate API, understand trade-offs, and set practical adoption criteria**. Do not use incubator APIs or code samples from older preview rounds as if they were still valid on Java 27.

## 1. When is Structured Concurrency useful?

Suppose an API building an account dashboard needs to fetch concurrently:

- Profile information from service A.
- Order list from service B.
- Credit limit from service C.

All three results are needed to compose one response. One option is submitting three tasks to an executor, holding three `Future` instances, and manually managing errors, timeouts, and cancellation. When the first task fails, code must remember to cancel the remaining tasks and wait for them to finish before returning a response. With nested tasks, tracking becomes even harder.

Structured Concurrency structures the execution flow:

~~~text
                   HTTP request
                         |
                   request handler
                         |
              StructuredTaskScope
                   /     |     \
                  /      |      \
          fetchProfile fetchOrders fetchCredit
                  \      |      /
                   \     |     /
                    join policy
                         |
                compose response
                         |
             scope close, no live
             subtasks left outside
~~~

The desired property is that child tasks **do not outlive indefinitely** the parent task once the parent's work is done.

### 1.1. Four main goals

1. **Structured lifetime:** the scope opens in `try-with-resources` and closes on exiting the block.
2. **Coordinated failure:** the policy (joiner) decides when to cancel remaining tasks and how to report errors back to the owner.
3. **Relational cancellation:** when the scope is cancelled, unfinished threads are interrupted.
4. **Observability:** relationships between scopes and subtasks can be represented in thread hierarchy inspection tools.

Do not treat this as a promise that every algorithm runs faster. Concurrent execution helps when tasks can progress independently, typically I/O-bound work; CPU-bound workloads remain bounded by cores, bandwidth, and coordination overhead.

## 2. Exact status in JDK 27

**In JDK 27, Structured Concurrency is a Seventh Preview API (JEP 533)**. It has gone through multiple preview rounds to incorporate feedback and refine its design.

| JDK | Status | What to understand |
|---|---|---|
| 21 | First Preview | Older model with `StructuredTaskScope` class and subclass-based policies |
| 22–24 | Subsequent preview rounds | API continued evolving; sample code does not automatically work on 27 |
| 25 | Fifth Preview — JEP 505 | Major shift: scope and `Joiner` combination policies; uses `open(...)` |
| 26 | Sixth Preview — JEP 525 | Further adjustments to result/timeout handling |
| **27** | **Seventh Preview — JEP 533** | **`StructuredTaskScope<T,R,R_X>`, `Joiner<T,R,R_X>`, failure typed via generic parameter and `ExecutionException` in the default policy** |

This table summarizes key points, not an exhaustive changelog of every JEP. Always check the **API specification for the exact running JDK**, especially when adapting code from Java 21–26 blog posts.

### 2.1. Preview differs from incubator and final

| Type | Meaning | For JDK 27 Structured Concurrency |
|---|---|---|
| Final/permanent API | Included permanently in Java SE per spec, released normally | **No** |
| Preview API | Design mature enough for broad evaluation, but not finalized | **Yes** |
| Incubator API/module | Experimental API delivered in a separate incubator module | **Not this feature's status in 27** |

Preview features may change names, signatures, behavior, or be withdrawn in a subsequent release. JDK 27 support for the API does not mean JDK 28 or every other Java runtime will support **the exact same signatures**.

### 2.2. Why is the package name `java.util.concurrent`?

On JDK 27, import:

~~~java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;
~~~

These types belong to `java.base`. No external dependency is needed just to obtain this API on JDK 27, and do not use `jdk.incubator.concurrent` as a current solution.

**However, preview must be enabled.** Having `java.util.concurrent` on the classpath/module graph is not enough to use APIs marked PREVIEW.

## 3. JDK 27 changes that easily break old examples

Important differences in JEP 533:

| Topic | Common older pattern | In JDK 27 |
|---|---|---|
| Scope type | `StructuredTaskScope<T,R>` in Java 25–26; or old classes in 21–24 | `StructuredTaskScope<T,R,R_X extends Throwable>` |
| Joiner type | `Joiner<T,R>` | `Joiner<T,R,R_X extends Throwable>` |
| Default error policy | Some JDK 26 examples catch `StructuredTaskScope.FailedException` | Default `join()` throws **`ExecutionException`** |
| Default timeout | Examples may use older exceptions or callbacks | `CancelledByTimeoutException` typically appears as the **cause** of `ExecutionException` |
| Customizing config | 26 had `open(Joiner, configOperator)` | **JDK 27 adds `open(configOperator)`** for the default policy |
| Custom Joiner | Older APIs may use an `onTimeout` callback name | In 27 the method is `timeout()` |
| Policy specification | Subclassing `ShutdownOnFailure/ShutdownOnSuccess` in early examples | `StructuredTaskScope.open(...)` and `Joiner` |

These differences are why you must **pin the JDK and read exact-version API docs**, rather than copying `new StructuredTaskScope.ShutdownOnFailure()` or `scope.joinUntil(deadline)` from older articles into Java 27 source code.

### 3.1. What does the third generic parameter `R_X` mean?

JDK 27 signature:

~~~java
StructuredTaskScope<T, R, R_X extends Throwable>
StructuredTaskScope.Joiner<T, R, R_X extends Throwable>
~~~

- `T`: the result type subtasks may return.
- `R`: the result type `join()` returns.
- `R_X`: the exception type `join()` may throw according to the joiner's policy.

`join()` has the conceptual signature:

~~~java
R join() throws R_X, InterruptedException;
~~~

For example, `allSuccessfulOrThrow()` can produce a scope with `R = List<T>` and `R_X = ExecutionException`. This is not just documentation: it lets the compiler check the exact checked exception type the caller must handle.

## 4. Standard lifecycle: open → fork → join → close

Common usage:

~~~java
try (var scope = StructuredTaskScope.open()) {
    var taskA = scope.fork(() -> computeA());
    var taskB = scope.fork(() -> computeB());

    scope.join();

    var result = combine(taskA.get(), taskB.get());
    // Handle result inside or after try as appropriate.
}
~~~

This illustrative pattern assumes `computeA`, `computeB`, and `combine` are defined. Complete programs follow in later sections.

### 4.1. Only the owner may coordinate the scope

The thread calling `StructuredTaskScope.open(...)` becomes the **scope owner**. The owner is responsible for `fork`, `join`, and `close`. Do not pass an open scope to another thread and have that thread call `join()`; the API can throw `WrongThreadException`.

### 4.2. No forking after join

A scope creates subtasks during its **forking phase**. After calling `join()`, do not `fork` new tasks into an already-joined scope; the API rejects it with `IllegalStateException`. For a new processing phase, open a new scope.

### 4.3. Must join after forking

If the owner forks tasks but skips `join` and closes the scope, `close()` cancels and waits for tasks to finish, then **throws `IllegalStateException`** per the API contract. Do not rely on `close()` as a "silent seamless join".

### 4.4. `close` waits for threads to actually finish

`close` requests cancellation if not already cancelled, interrupts live tasks, and **waits for all threads forked within the scope to terminate**. Therefore, code outside `try` does not proceed while child threads of the scope are still running.

This **does not mean the scope imposes a hard timeout**: if a subtask does not cooperate with interruption (such as uninterruptible native code), `close` can be delayed indefinitely.

## 5. Compiling and running preview on Java 27

For a file `StructuredScopeDemo.java` using `StructuredTaskScope`:

~~~shell
javac --release 27 --enable-preview -encoding UTF-8 StructuredScopeDemo.java
java --enable-preview StructuredScopeDemo
~~~

`javac` must be the **JDK 27** compiler, and `java` must also run on **JDK 27**.

Check:

~~~shell
java --version
javac --version
~~~

### 5.1. Why use both `--release 27` and `--enable-preview`?

Under preview rules, the compiler needs to know the exact **current release** enabling the trial feature. Do not run `javac --release 21 --enable-preview` on JDK 27 expecting to try JDK 27 Structured Concurrency under an older target.

### 5.2. Runtime configuration is also mandatory

A class compiled with preview may depend on the preview class-file version of the exact target JDK (typically carrying **minor version 65535**). A runtime from another release may reject that class even with preview enabled. Do not distribute a Java 27 preview artifact as a cross-platform library JAR expecting it to run on Java 21/25/26.

In Maven/Gradle, configure compiler, test JVM, and runtime deployment with appropriate preview options. `--enable-preview` is **not** `--enable-native-access` or `--add-modules`.

### 5.3. Running preview carries version risk

- The API may fail to compile when upgrading to the next JDK.
- Preview bytecode has release-bound runtime restrictions.
- IDEs, formatters, static analyzers, agents, and coverage tools must support JDK 27.
- You may need to maintain a non-preview implementation as a fallback.

If a project publishes a library for customers across multiple JDKs, think carefully before exposing preview types in public APIs.

## 6. Complete example: two independent services, both results needed

This uses JDK 27's **default policy**: succeeds when all subtasks succeed; the first failure causes the scope to cancel remaining tasks and `join()` throws `ExecutionException`.

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class StructuredScopeDemo {

    record Profile(String displayName) {}

    record Orders(int count) {}

    record Dashboard(Profile profile, Orders orders) {}

    static Profile fetchProfile() throws InterruptedException {
        // Simulates an interruptible I/O call.
        Thread.sleep(150);
        return new Profile("Linh");
    }

    static Orders fetchOrders() throws InterruptedException {
        Thread.sleep(100);
        return new Orders(5);
    }

    static Dashboard loadDashboard()
            throws InterruptedException, ExecutionException {

        try (var scope = StructuredTaskScope.open()) {
            Subtask<Profile> profile =
                    scope.fork(StructuredScopeDemo::fetchProfile);

            Subtask<Orders> orders =
                    scope.fork(StructuredScopeDemo::fetchOrders);

            // Succeeds when both complete; throws on failure.
            scope.join();

            return new Dashboard(profile.get(), orders.get());
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadDashboard());
    }
}
~~~

Run with Java 27 using the commands in section 5. Output is deterministic:

~~~text
Dashboard[profile=Profile[displayName=Linh], orders=Orders[count=5]]
~~~

The exact start or finish order of the two subtasks **is not fixed**. Both can progress concurrently because their operations do not depend on each other's results.

### 6.1. Why call `get()` only after `join()`?

`Subtask.get()` returns the result when the subtask has succeeded, but **does not block/wait like `Future.get()`**. With the default policy, after `scope.join()` returns normally, both subtasks have succeeded so `get()` is valid. If a task fails, `join()` throws an exception, and code must not unconditionally continue to `get()`.

### 6.2. What if one task fails?

- The default scope is cancelled upon failure.
- Still-running tasks receive an interrupt request.
- `join()` throws `ExecutionException` whose cause is the failed subtask's exception.
- `close()` still waits for threads created by the scope to terminate.

**Cancellation does not guarantee instant termination:** a task blocked on a call that ignores interruption can still cause `close()` to wait for a long time.

## 7. Homogeneous types example: `Joiner.allSuccessfulOrThrow`

When subtasks return the **same type**, a Joiner lets `join()` return a list of results instead of tracking individual `Subtask` handles:

~~~java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class AllResultsDemo {

    static List<String> fetchBoth()
            throws InterruptedException, ExecutionException {

        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {

            scope.fork(() -> "result A");
            scope.fork(() -> "result B");

            return scope.join();
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> results = fetchBoth();
        System.out.println(results);
    }
}
~~~

`Joiner.<String>allSuccessfulOrThrow()` waits for all tasks to succeed and returns `List<String>` from `join()`. If any subtask fails, the joiner requests cancellation and `join()` throws `ExecutionException`. The list holds **domain results**, not subtask exceptions.

In this example there is no reason to use early-preview subclasses like `ShutdownOnFailure`.

## 8. "Fastest path" example: `Joiner.anySuccessfulOrThrow`

If two backup endpoints return equivalent results and you only need **one** successful outcome:

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class FirstSuccessDemo {

    static String query(String replica, long delay)
            throws InterruptedException {

        Thread.sleep(delay);
        return "response from " + replica;
    }

    static String firstSuccess()
            throws InterruptedException, ExecutionException {

        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {

            scope.fork(() -> query("replica-A", 300));
            scope.fork(() -> query("replica-B", 100));

            return scope.join();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(firstSuccess());
    }
}
~~~

`anySuccessfulOrThrow`:

- Returns the result from the **first subtask to succeed**.
- Requests cancellation of unfinished subtasks once one succeeds.
- If **all** fail, `join()` throws `ExecutionException`.
- `close()` still waits for remaining threads to finish, even after `join()` already produced a result.

Do not assume "replica-B always wins" merely because its delay is shorter; scheduling and real environments vary. Racing two backup services must also respect **idempotency, rate limits, and domain rules**. Do not race multiple tasks for write operations with side effects without an appropriate coordination protocol.

## 9. Configuring name, timeout, and thread factory

JDK 27 provides the **`StructuredTaskScope.open(configOperator)`** overload, which uses the default policy while allowing configuration customization.

~~~java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class ScopeConfigurationDemo {

    static String load() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                config -> config
                        .withName("load-account")
                        .withTimeout(Duration.ofSeconds(2)))) {

            var a = scope.fork(() -> {
                Thread.sleep(100);
                return "A";
            });
            var b = scope.fork(() -> {
                Thread.sleep(100);
                return "B";
            });

            scope.join();
            return a.get() + b.get();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(load()); // AB
    }
}
~~~

Characteristics:

- `withName(...)` aids monitoring; it does not alter logic.
- `withTimeout(...)` starts counting **when the scope opens**, not merely when `join()` is called.
- Timeout expiration before or during `join()` cancels the scope.
- Under the default policy, `join()` throws `ExecutionException`, whose **cause** is typically `StructuredTaskScope.CancelledByTimeoutException` on timeout.
- `close()` still waits for subtasks that have not stopped. Timeout is a **cancellation request + timeout outcome**, not a hard upper bound on total method execution time.

### 9.1. Handling errors and timeouts via cause

~~~java
try {
    String value = ScopeConfigurationDemo.load();
    System.out.println(value);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    if (cause instanceof
            StructuredTaskScope.CancelledByTimeoutException) {
        System.err.println("Scope timed out");
    } else {
        System.err.println("Subtask failed: " + cause);
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    System.err.println("Owner was interrupted");
}
~~~

This snippet must be placed inside a method or valid Java structure. In JDK 27, `CancelledByTimeoutException` **is not thrown directly as a checked exception by default `join()`**; it is the cause of `ExecutionException`.

### 9.2. Configuring a virtual-thread factory

By default, a scope creates **unnamed virtual threads** for each subtask. You can name them:

~~~java
var factory = Thread.ofVirtual().name("worker-", 0).factory();

try (var scope = StructuredTaskScope.open(
        cfg -> cfg.withThreadFactory(factory)
                  .withName("sample-scope"))) {
    scope.fork(() -> System.out.println(
            Thread.currentThread().getName()
    ));
    scope.join();
}
~~~

This configuration **does not turn virtual thread creation into a thread pool**. If using platform threads instead of virtual threads, consider resource limits, latency, and thread starvation risks; changing the thread factory does not solve every deadlock.

## 10. Comparing common join policies in JDK 27

| Policy | Wait / cancel condition | `join()` return/exception | When to use |
|---|---|---|---|
| `open()` | Wait for all to succeed, or first task failure | `null` or `ExecutionException` | Task results have different types |
| `open(configOperator)` | Same as default policy, with configuration | `null` or `ExecutionException` | Need name/timeout/thread factory |
| `Joiner.allSuccessfulOrThrow()` | All succeed; fail-fast on error | `List<T>` or `ExecutionException` | All subtasks share one type and all are required |
| `Joiner.awaitAllSuccessfulOrThrow()` | All succeed; fail-fast | `null` or `ExecutionException` | Only need success/failure; holding `Subtask` handles yourself |
| `Joiner.anySuccessfulOrThrow()` | One success suffices; then cancel others | `T` or `ExecutionException` | Replicas, fallback/hedged reads |
| `Joiner.allUntil(Predicate)` | Wait for all or until predicate triggers cancel | `List<Subtask<T>>` | Custom result-driven stopping policy |

**There is no single "best" policy for every domain.** Failure reaction, timeout, and result rules must be defined before choosing a joiner.

### 10.1. Default is not "wait for all despite errors"

The default policy is **fail-fast**: once one task fails, unfinished tasks are requested to cancel and the owner receives the failure at `join`. If you need to collect both successes and failures across all tasks, use a collecting joiner or appropriate logic—do not assume default waits for every result.

### 10.2. `allUntil` differs from `anySuccessfulOrThrow`

`allUntil` lets a predicate inspect **each subtask's state/result** to decide whether to stop early. It does not automatically throw just because a single subtask fails. After `join()`, the list may contain subtasks in `SUCCESS`, `FAILED`, or `UNAVAILABLE` (if cancelled before completion). The caller must check states.

## 11. JDK 27: typed exception mapping with Joiner

JEP 533 brings exception information into the generic type `R_X`. Factory methods accept an exception mapper function, for example:

~~~java
Joiner.<String, AppFailure>allSuccessfulOrThrow(AppFailure::new)
~~~

With `AppFailure` as an application-defined exception type, `join()` has the contract to throw that exception type.

Complete example:

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class TypedFailureDemo {

    static class AppFailure extends Exception {
        AppFailure(Throwable cause) {
            super("A subtask failed", cause);
        }
    }

    static List<String> fetchAll()
            throws InterruptedException, AppFailure {

        try (var scope = StructuredTaskScope.open(
                Joiner.<String, AppFailure>
                        allSuccessfulOrThrow(AppFailure::new))) {

            scope.fork(() -> "A");
            scope.fork(() -> "B");

            return scope.join();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(fetchAll());
    }
}
~~~

This example illustrates how **JDK 27 binds exception types to Joiner**, not a guarantee that domain exceptions are constructed from every error type in the exact same way.

An exception mapper should preserve the original **cause** for diagnostics. On timeout, for this kind of joiner, the mapper receives `CancelledByTimeoutException` as input per contract.

## 12. `Subtask` is not a `Future`: states and results

`StructuredTaskScope.Subtask<T>` is a handle to a forked task. Key methods:

| API | Meaning |
|---|---|
| `state()` | Current state: `UNAVAILABLE`, `SUCCESS`, `FAILED` |
| `get()` | Returns result of a succeeded task; not a blocking wait |
| `exception()` | Returns throwable if the task failed |
| `fork(Callable)` | Spawns a thread running a value-returning subtask |
| `fork(Runnable)` | Spawns a thread running a non-value-returning subtask; `get()` is `null` on success |

~~~text
Subtask starts
      |
 UNAVAILABLE ----- scope cancelled ------> UNAVAILABLE*
      |
  +---+----+
  |        |
 SUCCESS  FAILED
  |        |
 get()   exception()

* A subtask not yet finished before cancellation may remain
  in UNAVAILABLE state even while its thread is receiving an interrupt.
~~~

Call `get()` only on `SUCCESS` tasks and `exception()` only on `FAILED` tasks. Calling them in the wrong state throws `IllegalStateException`. In owner code, reading results is normally done **only after `join()`**. A special case allowed by Javadoc is calling them inside `Joiner.onComplete` on a subtask in the appropriate state.

### 12.1. Results of cancelled tasks are not valid results

Once a scope requests cancellation, unfinished tasks may still run briefly. Do not call `get()` or assume tasks have stopped simply because `scope.isCancelled()` returns `true`. `close()` must wait for threads to actually terminate.

## 13. Subtask failures and owner exceptions

A program has at least three failure paths:

1. **Subtask failure:** the `Callable` throws an exception/error; the policy may cancel the scope and `join()` surfaces the error.
2. **Owner interruption:** the owner thread is interrupted before or while waiting in `join()`; the method throws `InterruptedException`.
3. **Resource cleanup failure / structure violation:** `close()` detects that the owner skipped `join`, used the wrong thread, or violated scope nesting order.

### 13.1. Handling `InterruptedException`

If not handling interruption at the current layer, prefer **propagating** via `throws InterruptedException` so the caller decides. If converting to a runtime exception, restore the interrupt status:

~~~java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> {
        Thread.sleep(100);
        return "OK";
    });
    scope.join();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Cancellation requested", e);
} catch (java.util.concurrent.ExecutionException e) {
    throw new IllegalStateException(
            "A subtask failed", e.getCause()
    );
}
~~~

When `join()` is interrupted, the scope still closes via try-with-resources; `close` requests cancellation and waits for children to exit. Never swallow interruption and return a result as if all tasks succeeded.

### 13.2. Do not call `join` multiple times after receiving an outcome

In JDK 27, the owner calls `join()` to obtain an outcome **once**, except when a prior `join()` threw `InterruptedException`. Once `join` returns a result or throws a domain/execution failure, do not call `join` again just to "get the result a second time".
## 14. `Joiner.allUntil`: collecting multiple results and stopping by condition

`Joiner.allUntil(Predicate)` fits when the caller wants to observe **multiple results** while having an early-stop condition, such as querying multiple sources and stopping once one reaches a quality threshold.

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;
import java.util.concurrent.StructuredTaskScope.Subtask.State;

public class ConditionalSearchDemo {
    record Candidate(String origin, int score) {}

    static Candidate search(
            String origin, int score, long delay)
            throws InterruptedException {
        Thread.sleep(delay);
        return new Candidate(origin, score);
    }

    public static void main(String[] args)
            throws InterruptedException {

        var joiner = Joiner.<Candidate>allUntil(
                task -> task.state() == State.SUCCESS
                        && task.get().score() >= 90
        );

        try (var scope = StructuredTaskScope.open(joiner)) {
            scope.fork(() -> search("index-A", 60, 100));
            scope.fork(() -> search("index-B", 95, 150));
            scope.fork(() -> search("index-C", 70, 200));

            List<Subtask<Candidate>> subtasks = scope.join();

            for (var task : subtasks) {
                switch (task.state()) {
                    case SUCCESS ->
                        System.out.println(task.get());
                    case FAILED ->
                        System.err.println(task.exception());
                    case UNAVAILABLE ->
                        System.out.println("Unavailable due to cancellation");
                }
            }
        }
    }
}
~~~

The condition `task.state() == State.SUCCESS && task.get().score() >= 90` is valid because `Joiner.onComplete` is allowed to inspect results of **already succeeded** subtasks. Do not call `get()` on `FAILED` or `UNAVAILABLE` tasks.

### 14.1. The list may contain multiple states

If one task achieves a high enough score before others finish, the scope is cancelled. `allUntil`'s `join()` returns the list of forked `Subtask`s; some may have succeeded, failed, or remain unavailable upon cancellation.

**Do not unconditionally run `subtasks.stream().map(Subtask::get)`.** Always check `state()` first. Unlike `allSuccessfulOrThrow`, `allUntil` does not automatically turn every task failure into an exception from `join()`.

### 14.2. Predicates and custom policies must be thread-safe

Predicates can be evaluated on subtask threads upon completion. Avoid mutating a shared `ArrayList` or non-atomic counter inside the predicate.

If implementing your own `Joiner<T,R,R_X>`, `onComplete` callbacks can run concurrently with other `onComplete` callbacks or with `onFork`, `result`, and `timeout`. Design joiner state to be safe under concurrent access.

## 15. Cancellation: interruption is a request, not a forced kill

When a policy, timeout, or `close` cancels a scope:

1. Tasks not yet started may not be run.
2. Running tasks receive an **interrupt**.
3. `join()` may return/throw early according to the policy.
4. `close()` still **waits for threads to actually stop**.

~~~text
Subtask A: fails
     |
     v
Joiner requests scope cancellation
     |
     +-- Subtask B: interrupted
     +-- Subtask C: interrupted
     |
     v
Owner receives error from join()
     |
     v
close(): waits for B and C to truly stop
     |
     v
Exits try-with-resources
~~~

### 15.1. Subtasks must cooperate with cancellation

~~~java
static String fetchData() throws InterruptedException {
    for (int attempt = 0; attempt < 5; attempt++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Subtask cancelled");
        }
        Thread.sleep(100);
    }
    return "ready";
}
~~~

For real I/O, verify how each client API responds to interruption or timeouts. **Scope deadlines do not replace DB/network client timeouts.**

### 15.2. Pitfall: swallowing interrupts in an infinite loop

~~~java
static void badTask() {
    while (true) {
        try {
            Thread.sleep(1000);
        } catch (InterruptedException ignored) {
            // Wrong: keeps looping and never finishes.
        }
    }
}
~~~

If this task runs inside a scope, `close()` can hang indefinitely after an error or timeout. Running on a virtual thread **does not** fix a loop that intentionally ignores interruption.

### 15.3. Cancellation does not roll back side effects

If a subtask already wrote to a database, sent a message, or modified a file before receiving an interrupt, that side effect may already have occurred. Structured Concurrency **does not provide transactions, exactly-once delivery, or automatic rollback**. When racing tasks for the fastest result, prefer read-only/idempotent operations or design appropriate compensating logic.

## 16. Virtual threads and Structured Concurrency are two distinct concepts

| Aspect | Virtual threads | Structured Concurrency |
|---|---|---|
| Primary problem | Cheap threads for many I/O-waiting tasks | Parent–child lifetime, joining, failure, cancellation |
| API | `Thread.ofVirtual()`, `Executors.newVirtualThreadPerTaskExecutor()` | `StructuredTaskScope.open/fork/join/close` |
| Java 27 status | Stable | **Seventh Preview** |
| Manages groups of subtasks? | No | Yes |
| Throttles DB connections? | No | No |
| Accelerates CPU-bound work by default? | No | No |

`StructuredTaskScope` uses virtual threads by default, though another `ThreadFactory` can be configured. That does not change **scope semantics**.

### 16.1. Do not confuse cheap threads with unlimited resources

If each request forks three subtasks hitting a database across thousands of concurrent requests, query volume can still be huge. You still need **connection pools, semaphores, rate limits, queues, or overload policies**. A scope neither limits connections nor creates downstream backpressure.

### 16.2. CPU-bound workloads

Parallel computation is not automatically faster than sequential execution when CPU cores or memory bandwidth are saturated. Benchmark on realistic workloads, measuring both throughput and system resources.

## 17. Comparing with `ExecutorService` and `Future`

`ExecutorService` and `Future` remain stable APIs, completely appropriate in Java 27.

| Scenario | ExecutorService/Future | StructuredTaskScope preview |
|---|---|---|
| Independent, long-lived background tasks | Suitable | Not the primary use case |
| Fan-out 2–5 I/O tasks for one request | Works; must coordinate errors/cancellations manually | Suitable if preview is acceptable |
| Fail-fast and cancelling siblings | Caller must implement | Supported by Joiner |
| Waiting for results | `Future.get()` blocks | `join()` blocks, `Subtask.get()` does not block |
| Propagating results/errors | Via Future | Outcome of `join()` and Subtask states |
| Multi-JDK libraries | Suitable | Risk of preview changes |
| Scheduled/background jobs | Suitable | Not a default replacement |

Stable API example:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> a = executor.submit(() -> "A");
    Future<String> b = executor.submit(() -> "B");
    System.out.println(a.get() + b.get());
}
~~~

This snippet assumes placement in a method declaring appropriate exceptions. If one `Future.get()` fails, the caller must decide whether to cancel remaining tasks, how to wait for cleanup, and how to bound time.

**`ExecutorService` is not obsolete technology.** Choose the tool by task lifecycle: background tasks outliving a request are a valid case that should not be forced into a request scope.

## 18. `ScopedValue` propagates context to subtasks

`ScopedValue` is a stable API in Java 27. When the owner opens a scope inside a binding, subtasks forked by that scope inherit the binding.

~~~java
import java.util.concurrent.StructuredTaskScope;

public class ScopedContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static String retrieve() {
        return "request-id=" + REQUEST_ID.get();
    }

    public static void main(String[] args) throws Exception {
        String output = ScopedValue.where(
                REQUEST_ID, "req-42"
        ).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var task = scope.fork(ScopedContextDemo::retrieve);
                scope.join();
                return task.get();
            }
        });

        System.out.println(output); // request-id=req-42
    }
}
~~~

The scope captures bindings at open time. On fork, the JDK verifies those bindings remain valid under structured scoping rules.

### 18.1. Shared references do not mean thread-safe

If a `ScopedValue` holds an `ArrayList` or mutable DTO and subtasks mutate it concurrently, a data race still occurs. Prefer immutable context objects, or synchronize when shared mutable state is unavoidable.

### 18.2. Do not extrapolate from `ScopedValue` to `ThreadLocal`

`ScopedValue` and `ThreadLocal` have different contracts. Ordinary `ThreadLocal` is per-thread and is not automatically inherited by virtual threads like `ScopedValue`. Do not use `InheritableThreadLocal` as a substitute without reviewing thread-factory inheritance rules and context security requirements.

## 19. Nested scopes: nested parent–child structures

A subtask can open its own scope and fork further subtasks:

~~~text
Request scope
   |
   +-- fetchProfile
   |
   +-- calculateRecommendations
          |
          +-- fetchSignals
          +-- fetchPolicies
          +-- fetchRates
~~~

Two-level example:

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class NestedScopeDemo {
    static String recommendations()
            throws InterruptedException, ExecutionException {

        try (var inner = StructuredTaskScope.open()) {
            var signal = inner.fork(() -> "signal");
            var policy = inner.fork(() -> "policy");
            inner.join();
            return signal.get() + "/" + policy.get();
        }
    }

    static String handle()
            throws InterruptedException, ExecutionException {

        try (var outer = StructuredTaskScope.open()) {
            var profile = outer.fork(() -> "profile");
            var recommendation = outer.fork(
                    NestedScopeDemo::recommendations
            );

            outer.join();
            return profile.get() + ":" + recommendation.get();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(handle());
    }
}
~~~

If the inner scope fails, `recommendations()` throwing `ExecutionException` becomes the failure of the **outer subtask**, and the outer scope handles it according to its own policy.

### 19.1. Must close in proper order

Child scopes must close in proper lifecycle nesting order. Closing an outer scope before a nested inner scope opened by the same owner, or exiting a `ScopedValue` binding out of structural order, can throw `StructureViolationException`. Do not catch and ignore it. Use try-with-resources to express nesting cleanly.

## 20. Observing structure via thread dumps

On JDK 27, you can generate a JSON thread dump:

~~~shell
jcmd <PID> Thread.dump_to_file -format=json thread-dump.json
~~~

Replace `<PID>` with the application's actual process ID. Appropriate attach permissions are required. The JSON can display **thread containers**, scopes, and virtual threads along with their parent/owner relationships.

### 20.1. Thread dumps are not distributed tracing

A thread dump captures a point-in-time snapshot, not a full record of every request/response or cross-service call. For tracing, combine distributed tracing, logs with correlation IDs, metrics, and scope names.

### 20.2. Never put secrets into scope names

Do not place tokens, passwords, or personal data in scope or thread names; such data can appear in thread dumps and diagnostic logs.

### 20.3. `isCancelled` does not mean all tasks are dead

`isCancelled()` can return true before threads are interrupted or exit. Only when `close()` completes is there a guarantee that no threads forked inside the scope remain running.

## 21. Overall deadline and per-downstream timeouts

A request often involves multiple bounds:

- HTTP request deadline.
- Connect and read timeouts for each external service.
- DB query timeout.
- Scope timeout.
- Cleanup time after cancellation.

~~~java
try (var scope = StructuredTaskScope.open(
        c -> c.withTimeout(Duration.ofSeconds(3)))) {
    scope.fork(() -> remoteCallA());
    scope.fork(() -> remoteCallB());
    scope.join();
}
~~~

This conceptual snippet assumes remote helpers and imports are defined. The timeout starts **when the scope opens**, not only when `join()` is invoked.

### 21.1. Do not stack independent timeouts beyond the deadline

If a request has a 5-second total budget, a subtask waiting 5 seconds on a DB followed by 5 seconds on HTTP already exceeds the budget. Propagate a shared deadline or compute remaining time for each downstream call.

### 21.2. Timeout is not a hard upper bound

When the scope timeout expires, it cancels and gives `join()` a timeout outcome, yet `close()` still waits for uncooperative tasks. Ensure downstream clients have their own timeouts and that cancellation actually interrupts ongoing I/O.

### 21.3. How does a custom Joiner handle timeouts?

In JDK 27, `Joiner.timeout()` is used to produce an outcome when the configured timeout expires. The default joiner typically throws an exception with `CancelledByTimeoutException` as cause. A custom joiner can be designed to return **partial results**, though it must clearly indicate that not all subtasks finished and must not be mistaken for full success.

## 22. Custom Joiner: use only when a custom policy is truly needed

JDK 27's built-in Joiner factories cover most needs. Write your own `Joiner<T,R,R_X>` only when you need policies such as:

- Stopping once at least K tasks succeed.
- Stopping once a result crosses a business threshold.
- Collecting statistics of both results and failures.
- Returning partial results on timeout, under explicit conditions.

| Method | Function |
|---|---|
| `onFork(Subtask)` | Called when a task is forked; may request cancellation |
| `onComplete(Subtask)` | Called when a task succeeds/fails; may be invoked concurrently |
| `result()` | Produces outcome on completion or non-timeout cancellation |
| `timeout()` | Produces outcome when the scope timeout expires |

**Custom Joiners must be thread-safe.** Do not use a mutable `ArrayList` modified by multiple `onComplete` callbacks without synchronization. `onComplete` can run concurrently with `onFork`, `result`, and `timeout`.

### 22.1. Joiners should not contain heavy business logic

A Joiner should decide **policy and coordination outcomes**; tasks such as writing to databases or sending messages belong in subtasks or the application layer. A long-blocking Joiner callback can delay completion/cancellation progress.

### 22.2. Do not reuse Joiner instances

Each scope needs a fresh Joiner. **Do not share a Joiner instance across scopes or reuse one after a scope closes**, because Joiners may retain per-scope state.

### 22.3. Usually you do not need a custom Joiner

If you need "all tasks succeed", use `Joiner.allSuccessfulOrThrow()`. If you need "any one success suffices", use `Joiner.anySuccessfulOrThrow()`. If you need "per-subtask stopping condition", try `Joiner.allUntil(Predicate)` before writing a complex custom policy.

## 23. Common design pitfalls

| Mistake | Impact | Fix |
|---|---|---|
| Copying `ShutdownOnFailure` from Java 21/22 | Does not match JDK 27 API | Use `StructuredTaskScope.open()` or Joiner |
| Catching `FailedException` from JDK 26 | Wrong checked exception on 27 | `ExecutionException` for the default policy |
| Declaring `StructuredTaskScope<T,R>` | Missing `R_X` generic parameter | Use `<T,R,R_X>` or `var` |
| Forgetting `--enable-preview` | Rejected by compiler/runtime | Enable on compiler, test JVM, and JDK 27 runtime |
| Using `--release 21` to compile JDK 27 preview | Invalid | `--release 27 --enable-preview` |
| Forking after `join()` | `IllegalStateException` | Open a new scope for the new phase |
| Skipping `join` after fork | `close()` may throw `IllegalStateException` | Always attempt `join` |
| Non-owner thread calls `join` | `WrongThreadException` | Only owner coordinates the scope |
| Calling `Subtask.get` before `join` | Invalid data / `IllegalStateException` | Join first; check state |
| Treating `isCancelled()` as all tasks stopped | Returning responses while threads remain live | Let `close()` ensure cleanup |
| Task intentionally swallows interrupts | `close` hangs forever | Cooperative cancellation, I/O timeouts |
| Racing two write operations | Duplicate side effects | Idempotency or a different policy |
| Assuming scope timeout is a hard timeout | Request still waits on cleanup | Downstream timeouts and deadlines |
| Sharing mutable objects via `ScopedValue` | Data race | Immutable context or synchronization |
| Forking too many DB jobs | Resource exhaustion | Connection pools, quotas, rate limits |
| Reusing a custom Joiner | State bleeds across scopes | Create a new Joiner per scope |
| Exposing preview types in library public API | Difficult for multi-JDK clients | Hide behind a stable interface |
| Testing only the happy path | Misses cancellation/hangs | Fault injection and timeout tests |
| Omitting JDK build in reports | Not reproducible | Pin JDK 27 vendor/build |

## 24. When to try — and not try — Structured Concurrency?

| Need | Assessment |
|---|---|
| An HTTP request needs independent I/O data and combines it | Strong candidate if preview is accepted |
| Fail-fast and cancelling sibling tasks | Strong candidate |
| Taking the result from the fastest read replica | Strong candidate with `anySuccessfulOrThrow` |
| Library code must run on Java 17/21/25 | Avoid exposing JDK 27 preview in public API |
| Continuously running background service | Prefer executors/schedulers with their own lifecycle |
| Native calls or uninterruptible I/O | Risk of `close` waiting long |
| Running thousands of CPU-bound tasks | Requires benchmarking and core limits |
| Subtasks have side effects hard to roll back | Requires domain design before racing |
| Organization forbids preview in production | Keep strictly in experiments |
| Learning or gathering JDK 27 API feedback | Appropriate in controlled environments |

### 24.1. Three practical decisions

- **EXPERIMENT:** test in an internal module pinned to JDK 27, with failure tests and a rollback plan.
- **HOLD:** stay on stable `ExecutorService`/`Future` and re-evaluate when product policy allows.
- **REJECT_FOR_USE_CASE:** unsuitable for the domain's task lifecycle or cancellation semantics.

There is no rule saying "Structured Concurrency is always better than every alternative" for every application. It excels at **subtask lifetime and coordination**, and does not replace transactions, backpressure, rate limiting, or resource management.

## 25. Controlled testing: designing a test matrix

Do not conclude an API is "safe" just because a program prints a successful output once.

| Scenario | Expected result / check criterion |
|---|---|
| Both subtasks succeed | `join()` returns normally, accurate result |
| Task A fails quickly, Task B waiting | `join()` throws `ExecutionException`, B requested to cancel |
| Task B interrupted | B cleans up and terminates in finite time |
| Both tasks fail | Default policy throws; verify cause |
| One task succeeds, another still running | `anySuccessfulOrThrow` returns result, remaining task cancelled |
| No task succeeds | `anySuccessfulOrThrow` throws per contract |
| Task ignores interrupt | Detect risk of `close` hanging |
| Scope timeout | Verify `CancelledByTimeoutException` cause |
| Timeout expires before `join` is called | Scope cancelled per policy on timeout |
| Owner interrupted during `join` | `InterruptedException`, cleanup still runs |
| Forgot `join` after fork | `close` reports misuse |
| Fork after `join` | `IllegalStateException` |
| Another thread calls `fork`/`join`/`close` | `WrongThreadException` |
| `Subtask.get()` when not `SUCCESS` | `IllegalStateException` |
| `allUntil` cancelled mid-way | May contain `UNAVAILABLE`; do not call `get` blindly |
| Nested scopes closed out of order | `StructureViolationException` |
| `ScopedValue` binding in subtask | Context correct, no leaks after scope |
| Custom Joiner under races | Stress test with many tasks completing concurrently |
| JDK preview flag missing | Compile/run rejected as expected |

### 25.1. Tests should not use sleep as a substitute for events

~~~java
Thread.sleep(100);
// Does not prove another task completed or was cancelled.
~~~

In tests, use `CountDownLatch`, `CompletableFuture`, or proper synchronization to coordinate scenarios deterministically, and set a deadline **on the test itself** to avoid hanging CI.

### 25.2. Fault injection

Create subtasks that simulate:

- Throwing `IOException`.
- Getting interrupted inside `Thread.sleep`.
- Ignoring interrupts (run **only in a separate test process with an external timeout**, never directly without a bound).
- Timing out downstream.
- Performing a side effect before cancellation.
- Failing during cleanup.

The goal is observing `join`, `close`, and business rules, not only fast/slow runtime.

## 26. Compatibility matrix for the target JDK

Because it is in preview, **the JDK version is part of the API contract**.

| Aspect | JDK 25 | JDK 26 | **JDK 27** |
|---|---|---|---|
| Structured Concurrency | Fifth Preview | Sixth Preview | **Seventh Preview** |
| JEP | 505 | 525 | **533** |
| Core API | Two-parameter generic Scope/Joiner | Continued timeout and Joiner refinements | **Three-parameter** generics, typed exceptions |
| Runtime flag | `--enable-preview` | `--enable-preview` | **`--enable-preview`** |
| Code compiled with preview for another release | Not compatible by default | Not compatible by default | Not compatible by default |
| Default exception policy | Must read API 25 | Must read API 26 | `ExecutionException` |

**Do not build one preview JAR and ship it across Java 25–27.** Compile and test against each release with matching sources if multi-JDK support is truly required; or keep public APIs stable and swap runtime-specific implementations.

### 26.1. Replacing legacy examples

Early-API example:

~~~java
// LEGACY PATTERN — DO NOT USE IN JDK 27:
// try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
//     ...
//     scope.join().throwIfFailed();
// }
~~~

JDK 27 pattern:

~~~java
try (var scope = StructuredTaskScope.open()) {
    var a = scope.fork(() -> "A");
    var b = scope.fork(() -> "B");

    scope.join();
    System.out.println(a.get() + b.get());
}
~~~

The second snippet sits inside a method importing `StructuredTaskScope` and handling `InterruptedException`/`ExecutionException` appropriately. Do not copy `throwIfFailed`, `ShutdownOnSuccess`, or `joinUntil` verbatim from old articles.

### 26.2. Catching errors changed since JDK 26

JDK 27 uses `ExecutionException` in the default policy; `FailedException` from earlier preview rounds is not the exception to catch in JDK 27 examples. Because `ExecutionException` is a checked exception, the compiler prompts callers to handle or declare `throws`.

With a custom Joiner, `R_X` can be an application-defined exception type, so do not write a generic catch assuming every Joiner throws `ExecutionException`.

### 26.3. Do not write code guessing future API changes

If a future JDK finalizes or changes Structured Concurrency, **re-read that release's JEP/API docs**. Do not write JDK 27 code based on early-access docs or unconfirmed specifications of an unreleased future version.

## 27. Build/test/deploy configuration and preview control

### 27.1. Compiler + runtime

Command-line example:

~~~shell
javac --release 27 --enable-preview -encoding UTF-8 StructuredScopeDemo.java
java --enable-preview StructuredScopeDemo
~~~

In CI, explicitly verify:

- The JDK running the compiler is JDK 27.
- The test runner actually executes on JDK 27.
- The runtime image/container uses JDK 27.
- `--enable-preview` is present on **both compiler and required test/runtime**.
- Dependencies, Java agents, coverage tools, and IDEs support the class-file version.

### 27.2. Maven (illustrative)

~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
</properties>
~~~

Combine with `--enable-preview` configuration for the Maven Compiler Plugin matching your project's plugin version, and configure `argLine` or equivalent so the test runner runs with preview enabled. This XML fragment illustrates only part of `pom.xml`, **not a complete configuration file**.

A Maven build launched with JDK 27 may still fork a different test JVM; verify the test runtime logs. Do not check only `mvn --version`.

### 27.3. Gradle (illustrative)

With the Gradle Java plugin, you can set a Java 27 toolchain and configure `--enable-preview` for compile/test/run tasks accordingly.

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}
~~~

This snippet configures only basic compile/test tasks, not every Java task or plugin in a project. Check Gradle/third-party plugin versions, `JavaExec`/application tasks, and runtime deployment separately.

### 27.4. Separating preview code from application core

A manageable architecture:

~~~text
application/
    stable-api/
         RequestAggregator
    implementation-stable/
         ExecutorService + Future
    implementation-jdk27-preview/
         StructuredTaskScope + Joiner
~~~

Illustrative layout. `stable-api` should not expose `StructuredTaskScope` preview types; both implementations can return the same DTOs or implement the same stable interface.

This reduces risk during experimentation, rollback, and future JDK upgrades. Even so, **do not** load preview classes into an unsupported JVM expecting them to work; distribution/module selection of implementations must respect compatible runtimes.

## 28. Case study: evaluating an account summary API

An application has a `GET /account/summary` handler needing three independent calls:

- `profile-service`: mandatory data.
- `orders-service`: mandatory data.
- `credit-service`: mandatory data.

### 28.1. Contract to define upfront

- If one downstream call fails, must the response be an error?
- Is returning partial data allowed?
- What is the total request deadline?
- Which operations have side effects versus read-only?
- Do downstream clients support interruption and timeouts?
- Are there per-downstream concurrency limits?
- When the request is cancelled, is cancellation propagated to the handler?

If **all three results are mandatory** and calls can cancel cooperatively, the default scope is a strong candidate.

### 28.2. Controlled design

~~~text
Owner: handle request
    |
    +-- open(default, timeout)
           |
           +-- fetchProfile (downstream timeout)
           +-- fetchOrders  (downstream timeout)
           +-- fetchCredit  (downstream timeout)
    |
    +-- join (fail-fast)
    |
    +-- combine typed results
    |
    +-- close scope
    |
    +-- emit response / error
~~~

Use a **shared deadline** at the request layer, passing remaining time to clients. If a timed-out client does not respond to interrupts, `close()` can still wait, so test thoroughly before production consideration.

### 28.3. Evaluation metrics

| Metric | Question |
|---|---|
| P50/P95/P99 latency | Did total request duration improve? |
| Error propagation | Does the cause reflect the true error origin? |
| Cancellation latency | After a failure, how quickly do sibling tasks stop? |
| Live virtual threads | Do any tasks outlive the scope? |
| DB/HTTP concurrent connections | Does it overload downstream services? |
| Heap/native memory | Does retained task state/stack grow? |
| Retries/side effects | Are there unwanted duplicate calls? |
| Observability | Do thread dumps/traces group tasks properly by request? |
| Operational overhead | Are build, startup, diagnostics, and rollback safe? |

### 28.4. Decision must be conditional

Example conclusion:

> JDK 27 Structured Concurrency may be trialed in an internal implementation provided JDK 27 preview flags are enabled across all environments, clients have cooperative timeouts/cancellation, failure/timeout tests are complete, and a fallback to `ExecutorService` exists. The API should not yet be treated as stable or exposed in public APIs depending on preview.

This is a **decision framework**, not a certification of production readiness for a specific system.

## 29. Selection and experiment approval criteria

| Criterion | What to verify | Blocker when |
|---|---|---|
| Status | JDK 27 Seventh Preview, JEP 533 | Team forbids preview |
| Version | JDK 27 compiler, tests, runtime exact build | Any environment forces another JDK |
| API | Source uses JDK 27 `open/fork/join/Joiner` | Old patterns copied and fail to compile |
| Lifecycle | All subtasks terminate before leaving scope | Uncooperative tasks hang |
| Error policy | Fail-fast, all-success, any-success match business logic | Unsafe side effects |
| Timeouts | Scope and downstream deadlines managed | No real time bounds |
| Resources | DB/HTTP limits, rate limits, queues/bulkheads | Risk of resource storms |
| Observability | Logs, tracing, JSON thread dumps suitable | Insufficient diagnostics |
| Testing | Success, fail, timeout, interrupt, nested, cancellation | Happy path only |
| Packaging | Preview enabled at compile/test/runtime | Runtime flags uncontrolled |
| Rollback | Tested stable adapter/fallback available | No fallback path |
| Documentation | JDK build, JEP/API refs, owner, and status recorded | Not traceable |

### 29.1. Suggested status matrix

- **UNKNOWN:** not yet verified on the exact JDK/API.
- **SUPPORTED_BY_JDK_PREVIEW:** API present in JDK, not yet project-tested.
- **TESTED:** engineering tests pass on the specific JDK/source combination.
- **READY_FOR_CONTROLLED_EXPERIMENT:** meets governance and rollback conditions.
- **NOT_APPROVED_FOR_PRODUCTION:** lacks preview authorization or sufficient evidence.
- **BLOCKED:** unacceptable bug in deadlines/cancellation/behavior.

These are suggested project-management states, **not a Java enum**.

## 30. Frequently asked questions

### 30.1. Has Java 27 finalized Structured Concurrency?

**No.** Per JDK 27 Release Notes and JEP 533, it is **Seventh Preview**. You must enable `--enable-preview` and accept the risk of API changes in other JDKs.

### 30.2. Does Java 27 have `StructuredTaskScope.ShutdownOnFailure`?

Do not use that subclass pattern for the current API. In Java 27, use `StructuredTaskScope.open()` or appropriate `Joiner`s. The subclass pattern belongs to early preview rounds.

### 30.3. Why does `join` throw `ExecutionException` instead of `FailedException`?

JEP 533 revised the exception model. In Java 27, the default `join()` policy throws `ExecutionException` when a subtask fails or the scope times out; on timeout, the cause is `CancelledByTimeoutException`.

### 30.4. Does `Subtask.get()` block like `Future.get()`?

No. It only returns the result once succeeded, without waiting. The owner must normally call `join()` first.

### 30.5. Is closing the scope guaranteed to take under 2 seconds with `withTimeout(2s)`?

No. Timeout requests cancellation and gives `join` a timeout outcome per policy. `close` still waits for child threads to actually stop; tasks ignoring interrupts can block indefinitely.

### 30.6. If using a scope, do we still need a `Semaphore`?

Possibly yes. Scopes manage task group lifetimes; they **do not** limit database connections or downstream concurrency.

### 30.7. Can a child scope be opened inside a subtask?

Yes. Each scope has its own owner and must close in proper nesting order. Failure from an inner scope can propagate as failure of the outer subtask.

### 30.8. Should we use `CompletableFuture` or `StructuredTaskScope`?

`CompletableFuture` excels at asynchronous composition and future graphs; `StructuredTaskScope` excels at synchronous-style fan-out combining subtasks with structured lifetimes. Choose based on the contract and preview tolerance.

## 31. Practical exercises

### Exercise 1: Default fail-fast scope

Create three subtasks, two returning values and one throwing `IOException`. Verify `join()` throws `ExecutionException` and unfinished task results are not read unconditionally.

**Question:** Why can you not just call `Subtask.get()` instead of `join()`?

### Exercise 2: Comparing joiner policies

Write two versions running three homogeneous tasks: one using `allSuccessfulOrThrow`, one using `anySuccessfulOrThrow`.

**Requirement:** describe differences when all three succeed, one fails, all fail, and one is very slow.

### Exercise 3: Timeout and close

Use `withTimeout(Duration.ofMillis(200))` with a long-sleeping interruptible subtask. Catch `ExecutionException` and inspect its cause.

**Question:** How can you test the case where a subtask ignores interrupts **without hanging the main test process**? Hint: separate process with a watchdog.

### Exercise 4: `ScopedValue`

Create a `ScopedValue<String>` holding a request ID, open a scope inside a binding, and have two subtasks print the ID.

**Question:** If the binding holds a mutable object and two tasks modify it concurrently, is it still safe?

### Exercise 5: `allUntil`

Use three tasks returning `record Candidate(int score)`. Pick a predicate stopping when a result reaches score at least 90. Observe `SUCCESS/FAILED/UNAVAILABLE` states of each subtask after `join()`.

**Question:** Why must you not call `get()` on every task in the list?

### Exercise 6: Checking compatibility

Compare `StructuredTaskScope` and `Joiner` signatures in JDK 26 and 27 per API docs, then compile code under JDK 27 with and without the preview flag.

**Question:** Why does enabling `--enable-preview` on another JDK not automatically guarantee running JDK 27 preview bytecode?

### Exercise 7: Production decision design

Create a table comparing `ExecutorService/Future` and `StructuredTaskScope` for an API making two external calls. Detail cancellation semantics, timeouts, resource limits, deployment support, rollback, and owner.

## 32. Checklist before adoption

- [ ] Confirmed exact target JDK is Java 27 and read **27** API docs?
- [ ] Recorded Structured Concurrency as **Seventh Preview / JEP 533**, not final?
- [ ] Enabled `--enable-preview` for exact Java 27 in compile and runtime?
- [ ] Avoided legacy `ShutdownOnFailure/ShutdownOnSuccess` APIs?
- [ ] Updated to `StructuredTaskScope<T,R,R_X>` and `Joiner<T,R,R_X>` if specifying generics?
- [ ] Caught/propagated `ExecutionException` under the default policy?
- [ ] With custom Joiners, handled the `R_X` exception type properly?
- [ ] Every scope opened in `try-with-resources`?
- [ ] Only the owner forks/joins/closes?
- [ ] Called `join()` after forking and never forked after joining?
- [ ] Never read `Subtask.get()` before success?
- [ ] Every task can complete or cancel within reasonable time?
- [ ] `close()` cannot get stuck on uninterruptible/blocking tasks?
- [ ] Overall deadline and downstream timeouts present?
- [ ] Race policies used only when side effects and duplicate calls are acceptable?
- [ ] Caps on connections, queues, and downstream resources in place?
- [ ] `ScopedValue` bindings contain no unsynchronized shared mutable state?
- [ ] Nested scopes closed in proper order?
- [ ] Custom Joiners thread-safe and never reused across scopes?
- [ ] Unit/integration/fault-injection tests covering failure/timeout/cancellation?
- [ ] Proper logs, metrics, thread dumps, and tracing in place?
- [ ] Library public APIs do not accidentally depend on preview if multi-JDK support is needed?
- [ ] Owner, approval criteria, and stable fallback implementation defined?
- [ ] Source revision, JDK vendor/build, and preview config pinned during testing?
- [ ] Re-evaluation plan exists when changing JDK releases?

## 33. Summary

- **Structured Concurrency in Java 27 remains Seventh Preview (JEP 533)**; it is not yet a permanent API.
- `StructuredTaskScope` groups related tasks inside a scope with an owner, `fork`, `join`, and `close`.
- **JDK 27 uses `StructuredTaskScope<T,R,R_X>` and `Joiner<T,R,R_X>`**; `join()`'s exception type sits in a generic parameter.
- The default policy is fail-fast: `join()` succeeds if all tasks succeed, or throws `ExecutionException` if one fails.
- Joiner factories like `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, and `allUntil` cover distinct coordination patterns.
- `Subtask.get()` **does not wait**; after join, inspect states and outcomes properly.
- Configured timeouts begin when the scope opens; **`close()` still waits for child threads to stop**, so tasks must cooperate with interruption.
- `ScopedValue` propagates context to subtasks, but does not automatically make mutable objects thread-safe.
- Virtual threads and Structured Concurrency complement each other; they do not replace rate limiting, transactions, resource quotas, or load testing.
- When using preview, **pin JDK 27, enable `--enable-preview` at compile and run time**, write tests for errors/cancellation/timeouts, and keep a rollback path.
- Adopt only when parent–child task structure is clear and the organization approves preview; `ExecutorService/Future` remains a sound stable choice in many cases.

## 34. Official references to verify against

- [JDK 27 Release Notes — Structured Concurrency (Seventh Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [Oracle Java SE 27 — Structured Concurrency Developer Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [StructuredTaskScope.Subtask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html)
- [StructuredTaskScope.Configuration — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html)
- [Java SE 27 Preview List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [Structured Concurrency — significant changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html)
- [JVM Specification 27 — Preview class files](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html)

**Verification rule:** examples in this lesson use APIs present in **Java SE 27**. When switching to another JDK, inspect that exact JDK's API docs and preview status; do not assume signatures or behavior remain unchanged.
