# JEP 499: Structured Concurrency — Fourth Preview in Java 24 and Current Usage

## 1. Lesson Objectives and Version Status

**Structured Concurrency** is a way of organizing multiple related tasks into a **group whose lifecycle is confined within a clear scope**. Instead of creating threads or futures and letting them run independently, the parent task opens a *scope*, starts child tasks (*fork*), waits for and processes the results (*join*), and then closes the scope. The code structure reflects the parent–child relationship of the work.

This lesson belongs to the **Structured Concurrency** chapter of the `JAVA_VERSION_JAVA24` module. The topic is **"JEP 499: Structured Concurrency, Fourth Preview"**. The parts of this knowledge that remain valuable today are the lifecycle model, error propagation, coordinated task cancellation, and observability. **Do not copy Java 24 API syntax verbatim into projects running on newer JDKs**, because the API has undergone major changes.

### Exact Status as of November 2026

| Version | JEP | Status | API Points to Remember |
| --- | --- | --- | --- |
| Java 21–23 | JEP 453, 462, 480 | Earlier previews | Conceptual foundation; do not use the old API verbatim for new code |
| **Java 24** | **JEP 499** | **Fourth Preview** | `StructuredTaskScope` is a **class**, with `ShutdownOnFailure` and `ShutdownOnSuccess` |
| **Java 25** | **JEP 505** | Fifth Preview | Major change: `StructuredTaskScope` is an **interface**, created via `open(...)`, policies separated into `Joiner` |
| **Java 26** | **JEP 525** | Sixth Preview | Further adjustments to scope configuration, timeout, and joiner |
| **Java 27** | **JEP 533** | **Seventh Preview** | `StructuredTaskScope<T,R,R_X>`, `join()` has an exception type declared by the joiner; default policy throws `ExecutionException` on failure |

**Key priority:** as of Java 27, Structured Concurrency **is still not a standard API and has no cross-version compatibility guarantee like a stable API**. Conversely, **virtual threads have been standardized since Java 21** (JEP 444); **Stream Gatherers were standardized in Java 24** (JEP 485). Do not conflate the status of these features simply because they are often used together.

> **Practical guidance:** Runnable examples following the **Java 27** API are placed in the main sections, with preview flags and the exact JDK version. Java 24/JEP 499 is explained only for recognizing and **upgrading legacy code**, not presented as the API to start new projects with. If a project does not accept preview features, use virtual threads with standardized `ExecutorService` utilities, or continue with a compatible design on a supported JDK version.

After this lesson, you will be able to explain why a group of concurrent requests needs a structured lifecycle; write `fork → join → close` examples using the new API; understand the "need all" or "need only one successful result" policies; handle cooperative cancellation, exceptions, and timeouts; and evaluate costs before adopting this in production.

## 2. The Problem: Threads and Futures Easily Outlive the Request Lifecycle

Consider an endpoint that aggregates a user profile. A single request needs to call **two independent services**:

- Service A fetches the user's name and profile details.
- Service B fetches the points or balance.

Calling sequentially is easy to understand, but total latency can be close to the **sum** of the two wait times. Running in parallel can reduce latency, yet managing threads/futures separately raises several questions:

1. If task A fails, who tells task B to stop?
2. If the parent request is cancelled, are child tasks waiting on the network still running?
3. Before returning the response, is it certain that all child work has finished?
4. Is the relationship between the parent request and child tasks visible in debugging/thread dumps?
5. Is the timeout controlled per individual call or across **the entire group of tasks**?

**Structured Concurrency** places all child tasks into the same scope. The parent task cannot treat the group as complete while child tasks are still running inside an unclosed scope. This is a **lifecycle management rule**, not an algorithm to make the CPU run faster.

```text
Request / parent task
└── Scope: aggregate profile
    ├── Subtask A: call profile service
    └── Subtask B: call points service

open → fork A and B → join according to policy → handle result/error → close
```

This relationship matters more than how many actual threads exist: **a scope can use virtual threads by default**, while its "structured" nature comes from the scope boundary and wait/cancellation policies.

## 3. Principles Still Applicable from JEP 499

### 3.1. A Scope Has One *Owner*

The thread that opens a `StructuredTaskScope` is the **scope owner**. The owner coordinates `fork`, `join`, and `close` according to the API rules; threads executing subtasks must not arbitrarily control the owner's scope. A subtask may open a **nested scope** for its own child work.

When using `try`-with-resources, `close()` is called even if the logic throws an exception. The scope and resources follow the block structure:

```text
try (var scope = StructuredTaskScope.open()) {
    scope.fork(taskA);
    scope.fork(taskB);
    scope.join();
} // close() is always called when exiting the block
```

**Do not use this sketch as a standalone program**; complete code for JDK 27 is in Section 5.

### 3.2. Lifecycle: fork → join → close

| Phase | Meaning | Author's Responsibility |
| --- | --- | --- |
| `open()` | Creates a scope owned by the current thread | Choose appropriate policy, configuration, and timeout |
| `fork(Callable)` | Starts a subtask; runs on a virtual thread by default | The subtask must handle interruption/cancellation and manage its own resources |
| `join()` | Waits or terminates according to **the scope's policy** | Inspect results/exceptions; do not assume every task succeeded |
| `Subtask.get()` | Retrieves the result of a successful subtask after a valid join | Read only in accordance with state and owner rules |
| `close()` | Prevents child work from escaping the scope lifecycle | Ensure closing via `try`-with-resources; understand that close may have to wait |

**Closing a scope does not mean work is cancelled immediately.** When cancellation is needed, the scope requests termination via **interrupt**; subtasks must cooperate, for example by using interruptible blocking operations or checking interrupt status themselves. `close()` **waits for child threads to actually finish**. If a subtask is stuck in a call that does not support cancellation, `close()` can be significantly delayed, or even never finish if the work hangs forever.

### 3.3. Outcome Is a Policy of the Whole Group

There are at least two distinct business needs:

- **Need all:** only return a result if **every** subtask succeeds. If one subtask fails, cancel the remaining unnecessary subtasks.
- **Need only one:** multiple equivalent sources provide data; pick **one successful result** and request the remaining tasks to stop.

In the new API, these choices are expressed using **`StructuredTaskScope.Joiner`**. Do not try to map each constructor of `ShutdownOnFailure`/`ShutdownOnSuccess` from Java 24 to a Java 27 constructor, as they are no longer part of the current API.

## 4. API Changes from JEP 499 to JEP 533

This is a **comparison table for reading source code and planning upgrades**, not a recommendation to reuse old preview APIs:

| Task | JDK 24 / JEP 499 — Old Syntax | JDK 27 / JEP 533 — New Approach |
| --- | --- | --- |
| Declare scope | Instantiate `new StructuredTaskScope<>()` or a policy-specific scope subclass | Call `StructuredTaskScope.open(...)` |
| Need all, cancel on failure | `new StructuredTaskScope.ShutdownOnFailure()` | Default `open()` or `open(Joiner.allSuccessfulOrThrow())` |
| Pick one successful result | `new StructuredTaskScope.ShutdownOnSuccess<T>()` | `open(Joiner.anySuccessfulOrThrow())` |
| Wait and check errors | `scope.join().throwIfFailed()` on `ShutdownOnFailure` scope | `scope.join()`; result and exception are determined by the joiner |
| Configure deadline | `joinUntil(Instant)` on the old scope type | `open(joiner, cf -> cf.withTimeout(Duration))` |
| Type structure | `StructuredTaskScope<T>` is a class | `StructuredTaskScope<T,R,R_X extends Throwable>` is an interface |
| Default failure exception | `throwIfFailed()` throws `ExecutionException` | `join()` throws checked `ExecutionException` on JDK 27 |

**Note:** Java 25–26 have intermediate APIs using `open/Joiner`, but differ from Java 27 in type parameterization and exceptions. Java 27 examples **must not be assumed to compile on Java 25/26** without adjustment. In Java 25–26, a failed `join()` typically threw `StructuredTaskScope.FailedException` under the respective preview; starting in Java 27, JEP 533 revised the contract for typed exceptions/`ExecutionException`. Always read the Javadoc of the **exact target JDK**, and do not mix snippets across preview generations.

> **Sensible upgrade path:** Keep the request → scope → subtasks → result model; replace `ShutdownOnFailure/ShutdownOnSuccess` subclasses with the **corresponding joiner**, update timeout configuration, update `catch` blocks around `join()`, and re-run interrupt/cancellation tests. **You cannot simply remove or keep preview flags** unchanged when upgrading from JDK 24 to JDK 27.

## 5. Current Example on JDK 27: Need Both Results

The following standalone example uses **JEP 533**; the two `Thread.sleep` calls merely simulate I/O waits and require no network. Create `ProfileDemo27.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class ProfileDemo27 {
    record Profile(String name, int points) {}

    static String fetchName() throws InterruptedException {
        Thread.sleep(250); // Simulates profile service
        return "An";
    }

    static int fetchPoints() throws InterruptedException {
        Thread.sleep(150); // Simulates points service
        return 120;
    }

    static Profile loadProfile()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var nameTask = scope.fork(ProfileDemo27::fetchName);
            var pointsTask = scope.fork(ProfileDemo27::fetchPoints);

            // Default policy: all must succeed.
            scope.join();

            return new Profile(nameTask.get(), pointsTask.get());
        } // close() encompasses the full lifecycle of the subtasks
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadProfile());
    }
}
```

**Run with JDK 27**, not JDK 24 or JDK 25:

```bash
java --version
java --enable-preview --source 27 ProfileDemo27.java
```

Or compile and run with the exact JDK 27:

```bash
javac --enable-preview --release 27 ProfileDemo27.java
java --enable-preview ProfileDemo27
```

Output:

```text
Profile[name=An, points=120]
```

Why is this program valid?

1. `open()` creates a default scope; `fork` starts two subtasks on virtual threads.
2. The parent task proceeds to `join()` and waits for both to **succeed**, or fail according to the policy.
3. Once `join()` succeeds, `nameTask.get()` and `pointsTask.get()` are allowed to retrieve the results.
4. If one subtask fails, `join()` throws **`ExecutionException`** by default; the remaining subtask is requested to stop, and `close()` ensures child threads terminate before the block exits.
5. Total wait time in this example is usually close to the **slower** task's duration plus scheduling overhead, rather than the sum of the two durations. That is not a guaranteed SLA.

**Avoid mistakes:** do not call `nameTask.get()` before `join()`; do not place `join()` outside the `try` block; do not swallow exceptions and return a "complete" profile with empty data.

### 5.1. Example "Need All Three Results" with Joiner

When subtasks share the **same result type**, `Joiner.allSuccessfulOrThrow()` builds a list of results in **fork order**, not completion order. JDK 27 example:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class AllResults27 {
    static List<String> lookupAll()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {

            scope.fork(() -> {
                Thread.sleep(200);
                return "A";
            });
            scope.fork(() -> {
                Thread.sleep(60);
                return "B";
            });
            scope.fork(() -> "C");

            return scope.join();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(lookupAll());
    }
}
```

Output:

```text
[A, B, C]
```

**Distinction:** subtasks may finish in C–B–A order, yet this joiner returns the `List` in **fork registration order**. Do not infer that logs, file writes, or network requests inside the subtasks also execute in that exact order.

## 6. JDK 27 Example: Need Only One Successful Subtask

Suppose two search sources are interchangeable. Once one source returns valid data, waiting for the other can stop. Use `Joiner.anySuccessfulOrThrow()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class FirstSuccess27 {
    static String search(String source, long delayMs)
            throws InterruptedException {
        Thread.sleep(delayMs);
        return "Result from " + source;
    }

    static String searchFirst()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {

            scope.fork(() -> search("source A", 400));
            scope.fork(() -> search("source B", 100));

            return scope.join();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(searchFirst());
    }
}
```

Under normal execution conditions, source B finishes first and the program prints:

```text
Result from source B
```

However, **completion order depends on the scheduler**, so unit tests should not assert "B always wins" without controllable synchronization. The API guarantees **returning one successful result**; if **all** subtasks fail, the joiner throws `ExecutionException`. Once a result is chosen, the scope requests the remaining subtasks to stop via interrupt; **closing the scope still waits for still-active threads to finish**.

### Choosing the Right Policy for the Problem

| Business Case | Appropriate Policy |
| --- | --- |
| Order aggregation requiring both customer name and price | `open()` or `Joiner.allSuccessfulOrThrow()` |
| Querying multiple equivalent data sources, taking one successful result | `Joiner.anySuccessfulOrThrow()` |
| Running multiple tasks and needing both success and failure status for each task | Choose a custom joiner/result-collection design rather than defaulting to fail-fast |
| One source fails while another must complete to produce a full report | Define a missing-data policy and collect typed results instead of assuming every failure must cancel the whole group |

Do not use "first success" if the two tasks have **irreversible side effects**, such as charging a payment twice or writing two records. Cancellation via interrupt does not mean undoing a command already sent to an external service.

## 7. Timeout and Cancellation: Understanding the Contract Correctly

A web request usually has a deadline. If subtasks may wait too long, setting a time limit at the **scope** level helps bound the wait time of **the entire group**, though timeouts at each I/O API are still necessary.

**JDK 27** example:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class ScopeTimeout27 {
    static void run() throws InterruptedException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow(),
                cf -> cf.withTimeout(Duration.ofMillis(150)))) {

            scope.fork(() -> {
                Thread.sleep(2_000);
                return "Done";
            });

            System.out.println(scope.join());
        } catch (ExecutionException e) {
            if (e.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.err.println("Scope timed out");
            } else {
                System.err.println("Subtask failed: " + e.getCause());
            }
        }
    }

    public static void main(String[] args) throws Exception {
        run();
    }
}
```

For JDK 27 and this joiner, if the timeout expires before the tasks complete, `join()` throws **`ExecutionException` with cause `CancelledByTimeoutException`**. This is a **JDK 27 preview-specific detail**; exception throwing differs in Java 25–26, so `catch` blocks must be updated when upgrading.

**A timeout does not guarantee the task terminates at exactly 150 ms.** The scope is cancelled, subtasks are interrupted, and `close()` must wait until child threads actually finish. For tasks waiting via `Thread.sleep`, interruption usually ends them quickly. For I/O/drivers/native calls that do not support interruption, configure separate timeouts and understand the client's behavior.

### 7.1. Subtasks Must Cooperate with Interruption

The following is a basic pattern when a task contains a loop:

```java
static void doWork() throws InterruptedException {
    while (!Thread.currentThread().isInterrupted()) {
        // Perform a small, interruptible step.
        Thread.sleep(100);
    }
}
```

If a method catches `InterruptedException` without rethrowing it, **restore the interrupt flag** when appropriate, release resources, and stop working. Avoid catching all `Exception`s and looping forever. Data written to external systems before cancellation may already have been processed: use **idempotency keys, transactions, timeouts, and bounded retries** where business logic requires them.

### 7.2. Parent Interrupted While Joining

`join()` can throw `InterruptedException`. With `try`-with-resources, scope closing still occurs, cancelling unfinished tasks and waiting for them to finish. Error handling should **respect the cancellation signal**: rethrow `InterruptedException` if the signature allows; do not turn it into "success" or swallow it and keep sending a response.

When using nested scopes, close them in the proper order and do not corrupt `ScopedValue` bindings. Violating structural rules can lead to `StructureViolationException`.

## 8. Virtual Threads, Scoped Values, and Observability

### 8.1. Structured Concurrency and Virtual Threads Are Not Synonymous

A **virtual thread** is a lightweight task execution mechanism useful for I/O-bound waiting; it has been an official feature since Java 21. **Structured Concurrency** is **a way to bind the lifecycle and errors of tasks** to a parent task; its API remains in preview in JDK 27.

- `StructuredTaskScope.open()` creates a virtual thread for each forked subtask by default.
- An appropriate `ThreadFactory` can be configured if genuinely needed. That does not remove scope/owner rules.
- Virtual threads do not inherently speed up CPU-bound computation on a fixed number of cores.
- **A scope is not a rate limiter or a global cap on subtask count.** If you fork tens of thousands of concurrent requests, external systems can still be overwhelmed; independent semaphores, request limits, and connection pools are needed.

### 8.2. Scoped Values in the Task Tree

**Scoped Values** have been a **standard API since Java 25 (JEP 506)**, used to pass immutable context within a scope. When a scope is opened within a region that has a `ScopedValue` binding, subtasks can **inherit the binding** according to API rules; nested scopes also reflect that context tree. This is the right solution when passing request IDs or read-only metadata without manually copying `ThreadLocal` across virtual threads.

**Do not place unsynchronized mutable shared objects into a scoped context** and assume all accesses will be safe. Binding inheritance does not replace data synchronization or resource ownership policies.

### 8.3. Debugging by Task Tree

A practical advantage of the parent–child structure is that monitoring tools can display scopes and subtasks as a tree. On supporting JVMs, inspect thread dumps using `jcmd` and use JDK Flight Recorder when analyzing latency, slow tasks, or I/O waits. Naming scopes where supported makes administration easier; **thread names, log ordering, and completion times are not deterministic business results**.

## 9. When to Choose StructuredTaskScope vs. a Standardized Solution?

| Need | Choice |
| --- | --- |
| One request fans out 2–10 independent I/O tasks, needing group cancellation on error | **Structured Concurrency** fits conceptually, though the `StructuredTaskScope` API is still preview; deploy only after accepting version constraints |
| Mapping many stream elements with virtual threads, bounded mapper concurrency, and preserving encounter order | `Gatherers.mapConcurrent` (**standard in Java 24+**) |
| Managing virtual threads without using preview APIs | `Executors.newVirtualThreadPerTaskExecutor()` (**standard in Java 21+**), combined with `Future` and explicit cancellation/waiting |
| Multi-step asynchronous pipeline integrating with `CompletionStage` APIs | `CompletableFuture` or an appropriate maintained library |
| Many calls to a service with a QPS quota | Rate limiter, semaphore, and I/O timeouts; do not rely solely on scopes |

**Stable `ExecutorService` example on Java 21+:**

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class StableAlternative {
    static String fetchName() {
        return "An";
    }

    static Integer fetchPoints() {
        return 120;
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> name = executor.submit(
                StableAlternative::fetchName
            );
            Future<Integer> points = executor.submit(
                StableAlternative::fetchPoints
            );

            try {
                System.out.println(name.get() + ": " + points.get());
            } finally {
                name.cancel(true);
                points.cancel(true);
            }
        }
    }
}
```

This is a **standard API**, but differs from Structured Concurrency: `Future` does not automatically organize parent–child relationships and fail-fast/first-success policies like a scope does, so the application must actively propagate errors, cancel unneeded work, and handle `close()` waiting on stuck tasks. Choose it for compatibility requirements, not because it is equivalent to every feature of Structured Concurrency.

## 10. Testing, Upgrading, and Common Mistakes

### 10.1. Do Not Mix Snippets Across Preview Versions

Common mistakes:

- `new StructuredTaskScope.ShutdownOnFailure()`: Java 24 syntax, **not** the Java 27 API.
- `scope.join().throwIfFailed()`: old return type and call chain, **not** how current `open()` reads errors.
- `catch (StructuredTaskScope.FailedException e)`: Java 25/26 example; not the default error from Java 27's `join()`.
- Taking `StructuredTaskScope<T,R>` from Java 25/26 verbatim into Java 27: Java 27 uses **three type parameters**.
- Using `joinUntil(Instant)` from Java 24 as a general timeout API: on JDK 27, use `Configuration.withTimeout(Duration)` on the corresponding factory.

**Rule:** Preview APIs must only be verified against **the exact JDK version**; do not assume source compatibility or binary compatibility across major version upgrades.

### 10.2. Compile and Run Flags

**Structured Concurrency on JDK 27** requires:

```bash
# Check tool versions
java --version
javac --version

# Run source file directly
java --enable-preview --source 27 ProfileDemo27.java

# Or compile and run class
javac --enable-preview --release 27 ProfileDemo27.java
java --enable-preview ProfileDemo27
```

**Use these commands only when `java`/`javac` are genuinely JDK 27.** Do not use `--release 24` in a JDK 27 compile command expecting to reproduce Java 24's preview; preview features are tied to the compiler/JVM's own version.

When comparing against the original JEP 499 lesson on **JDK 24**, the corresponding version flags are `--enable-preview --source 24` (source-file mode) or `javac --enable-preview --release 24`. That is a **historical configuration for reproducing JDK 24**, not current deployment guidance.

### 10.3. Key Test Scenarios

1. **All succeed:** two subtasks each return values, `join()` succeeds, and the result is aggregated properly.
2. **One subtask fails:** verify the exception surfaces at the owner, other tasks are requested to cancel, and business errors are not swallowed.
3. **Fastest source succeeds:** using `anySuccessfulOrThrow()`, verify it returns **one** result; do not assume a fixed winner under a real scheduler.
4. **All sources fail:** the "first success" policy must report an error, not return `null` as a successful result.
5. **Timeout:** set a timeout shorter than the simulated sleep; on JDK 27 verify `ExecutionException` has `CancelledByTimeoutException` as its cause when using the appropriate default joiner.
6. **Uncooperative subtask:** use a controlled test environment to verify that a task ignoring interruption can delay `close()`; do not create infinite loops in automated test suites.
7. **Realistic load:** measure throughput, p95/p99, connection pools, request counts to target services, and resource leaks; do not rely solely on `Thread.sleep` timings to draw production conclusions.

When benchmarking Structured Concurrency, compare it against alternatives using **the same cancellation/error policy and concurrency level**. Otherwise, timing differences may come from semantic differences rather than the API itself.

## 11. Practice Exercises

1. **Distinguish the two models:** explain why an `ExecutorService` with virtual threads does not automatically bind all futures to a parent request like a structured scope does.
2. **Aggregate results:** modify `ProfileDemo27` to add a subtask fetching order count; return `Profile` only when all three succeed.
3. **Fail-fast:** in `ProfileDemo27`, make one subtask throw `IllegalStateException`. Inspect `ExecutionException.getCause()` and verify no successful profile is returned.
4. **First success:** make source A fail first and source B succeed later; verify that `anySuccessfulOrThrow()` waits for source B and returns B's result.
5. **Timeout:** run `ScopeTimeout27`, then increase the timeout above the sleep duration; compare the success branch and timeout branch.
6. **Upgrade:** find places in Java 24 code using `ShutdownOnFailure`, `ShutdownOnSuccess`, `joinUntil`, and `throwIfFailed`; create a checklist to migrate to `open/Joiner/withTimeout`, Java 27-style exception handling, and re-test.

**Verification hints:** (1) the difference lies in lifecycle/cancellation policy, not physical threads; (3) in Java 27, `join()` reports errors via `ExecutionException` under the default policy; (4) "first success" does not mean "first completion"; (6) you cannot simply rename classes or drop preview flags.

## 12. Version-Accurate Official Documentation

- [OpenJDK — JEP 499: Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): original Java 24 context.
- [Oracle JDK 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html): fork/join/close lifecycle and Fourth Preview API examples.
- [Oracle JDK 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [`ShutdownOnFailure`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html): for recognizing **legacy** code when upgrading.
- [OpenJDK — JEP 505](https://openjdk.org/jeps/505), [JEP 525](https://openjdk.org/jeps/525): Java 25–26 previews and design changes.
- [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): current status in Java 27.
- [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): usage workflow and `Joiner` in Java 27.
- [Oracle JDK 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [`Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): type signatures, policies, timeouts, and exceptions.
- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): official virtual threads foundation since Java 21.
- [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506): context binding mechanism standardized in Java 25.

**Summary:** JEP 499 is **Java 24's Fourth Preview** milestone, not a guarantee that the old API was stable. The enduring value is the model where **a parent manages child task lifecycles, fork/join/close, and error/cancellation policies**. When trying the modern API on JDK 27, use **`StructuredTaskScope.open(...)` + `Joiner`**, enable preview for **JDK 27 specifically**, and account for potential changes in future Java releases.
