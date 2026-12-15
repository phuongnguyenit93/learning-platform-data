# StructuredTaskScope Using the Preview API of the Exact JDK in Use

## 1. Learn Durable Concepts, Bind Source Code to a Specific Version

An endpoint needs to fetch a user profile and an unread notification count from two independent sources. Both calls can run concurrently, yet both serve the same request. When a required branch fails or the request is cancelled, we need related work to finish before leaving the handling scope.

`StructuredTaskScope` represents that group of work as a scope with a clear lifecycle. However, while the API is in **preview**, the same class or method name is not guaranteed to share identical signatures or behavior across different JDK releases.

In the Java 22 module, the lasting knowledge consists of parent-child task relationships, work-group lifetime, result-waiting policies, and cooperative cancellation. Java 22 provides Structured Concurrency in its second preview, not the feature's first appearance.

**Version milestone for this article: 2026-11-25.** Java 27 has been released and Structured Concurrency remains in its seventh preview, JEP 533. The complete programs below target **JDK 27**, to teach modern usage. If your project uses JDK 22, 25, or 26, you must check the API for that exact version; do not copy JDK 27 examples verbatim and merely change compiler flags. See [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) and [Java 27 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-27-and-strengthens-post-quantum-cryptography-support-2026-09-15/).

The goal of this article is to help you pick the right documentation, configure the right toolchain, and understand what happens in the `open → fork → join → close` sequence.

## 2. Identifying the Right API Generation

### 2.1. Comparison Table to Avoid Mixing Preview Rounds

| JDK | API Identifying Sign | Meaning When Reading Examples |
| --- | --- | --- |
| 22 | `StructuredTaskScope<T>` is a class; has policies like `ShutdownOnFailure` and `ShutdownOnSuccess` | This is the preview design at Java 22; do not use it as a modern API template for JDK 27 |
| 25 | `StructuredTaskScope<T, R>` is a sealed interface; opened with `open`, uses `Joiner` | Moved to the new API model, but still requires reading JDK 25's own signatures and exceptions |
| 26 | Still `StructuredTaskScope<T, R>`; further changes to `Joiner`, group results, and timeout | An example using `open` is not enough to conclude it is compatible with JDK 25 or 27 |
| 27 | `StructuredTaskScope<T, R, R_X extends Throwable>`; the exception type is part of the API | This is the baseline for all programs in this article |

This table helps identify code provenance, not write new code using older preview designs. Direct references: [JDK 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

For example, with default `open()`, JDK 25–26 used `StructuredTaskScope.FailedException` to represent task errors. JDK 27 uses `ExecutionException`, which is a checked exception. Therefore, `catch` blocks or `throws` clauses must also be reviewed when switching versions. Not only did the scope factory method name change.

Several signs indicating you should stop and verify the version:

- Code uses constructors or policy classes from an earlier API generation, while the documentation you are reading targets JDK 27.
- `StructuredTaskScope` is declared with a different number of type parameters than the documentation of the JDK being compiled against.
- `join()` returns a different type than the variable receiving the result.
- A `catch` block references an exception that does not exist in the active API.
- A custom `Joiner` example has a timeout method that differs from the interface required by the compiler.

### 2.2. Three Type Parameters in JDK 27

In JDK 27, the generic form can be read as:

```java
StructuredTaskScope<T, R, R_X>
```

| Parameter | Role |
| --- | --- |
| `T` | Bound on the result type of subtasks |
| `R` | Return type of `join()` |
| `R_X` | Result exception type that the scope's policy can cause `join()` to throw |

`InterruptedException` is still declared separately by `join()`. It is not replaced by `R_X`.

In typical examples, using `var` when opening a scope avoids verbose type declarations. You still need to understand the chosen `Joiner` to know what `join()` returns and what errors it can throw.

## 3. Compiler, Runtime, and Documentation Must Match Versions

### 3.1. Identify the JDK Actually in Use

Before running JDK 27 examples, check:

```shell
java -version
javac -version
```

Both must point to JDK 27. In PowerShell, you can inspect the paths of the selected executables:

```powershell
(Get-Command java).Source
(Get-Command javac).Source
```

The terminal's JDK, the project JDK in the IDE, and the build tool's Java toolchain may differ. The terminal reporting Java 27 does not prove that test processes or applications launched by the IDE also use Java 27.

### 3.2. Enable Preview at Both Stages

For `DashboardDemo.java` in the next section, compile and run with:

```shell
javac --enable-preview --release 27 -encoding UTF-8 DashboardDemo.java
java --enable-preview DashboardDemo
```

Or run the source file directly with JDK 27:

```shell
java --enable-preview --source 27 DashboardDemo.java
```

| Setting | Effect |
| --- | --- |
| `javac`'s `--enable-preview` | Allows compiling code that depends on preview features |
| `--release 27` | Selects Java 27 language level, API, and target class file format |
| `java`'s `--enable-preview` | Allows the JVM to load and run code relying on preview features of that version |

Enabling preview at compile time does not automatically enable preview for the JVM running the application. Classes depending on preview features must run on the matching major release with preview enabled. Do not treat switching to a newer JVM as a way to run preview binaries unmodified from an older release; recompile against the target JDK's API.

Similarly, a newer compiler does not provide a mode to arbitrarily reconstruct old preview APIs simply via `--release`. When working with a specific release's preview features, select that release's toolchain. Refer to [JDK 27 `javac` guide](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) and [JDK 27 `java` guide](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 4. Lifecycle of a Scope in the JDK 27 API

A scope has an **owner thread**: the thread that opens the scope. The owner coordinates the work and is responsible for terminating the scope.

```text
Owner opens scope
    ├── fork task A ───────────► A executes
    ├── fork task B ───────────► B executes
    ├── join: obtain result or error per policy
    ├── process result if available
    └── close: ensure child threads have finished
Owner continues work outside scope
```

The four steps have distinct responsibilities:

| Step | Responsibility |
| --- | --- |
| `open(...)` | Creates a scope with the chosen result policy and configuration |
| `fork(...)` | Submits a subtask to the scope; returns a `Subtask` as a handle |
| `join()` | Waits for the result condition per policy; returns a result or throws an exception |
| `close()` | Ends the scope and waits for subtask threads to terminate |

Use `try`-with-resources so `close()` is called when leaving the block, even if result processing throws an error. In this API, the owner is the caller of `fork`, `join`, and `close`; a scope is not a shared queue for arbitrary threads to submit work into.

The default configuration creates virtual threads for subtasks. That is the default scope's execution mechanism, not a cap on external service calls. If an endpoint is only allowed a limited number of open connections, it still needs its own throttling mechanism.

## 5. Complete Example: Both Results Required

The `DashboardDemo.java` program simulates two independent I/O calls. `Thread.sleep` only represents waiting time, not a performance benchmark.

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class DashboardDemo {
    private record User(long id, String name) {}
    private record Dashboard(User user, int unreadMessages) {}

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        boolean failMessages = args.length > 0 && "fail".equals(args[0]);
        Dashboard dashboard = loadDashboard(failMessages);
        System.out.println(dashboard);
    }

    private static Dashboard loadDashboard(boolean failMessages)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> loadUser());
            var messages = scope.fork(() -> loadUnreadMessages(failMessages));

            scope.join();

            return new Dashboard(user.get(), messages.get());
        }
    }

    private static User loadUser() throws InterruptedException {
        Thread.sleep(120);
        return new User(42L, "An");
    }

    private static int loadUnreadMessages(boolean fail)
            throws InterruptedException, IOException {
        Thread.sleep(80);
        if (fail) {
            throw new IOException("message service unavailable");
        }
        return 3;
    }
}
```

Run using the commands in section 3. When both tasks succeed, expected output:

```text
Dashboard[user=User[id=42, name=An], unreadMessages=3]
```

Run the failing branch:

```shell
java --enable-preview DashboardDemo fail
```

With the default `open()` in JDK 27:

- If all subtasks succeed, `join()` completes normally and returns `null`; the program reads both results via the handles.
- If one subtask fails, the scope cancels incomplete work and `join()` throws `ExecutionException`, whose cause is the subtask's error.
- `close()` still executes before `loadDashboard` actually returns or propagates the exception outward.

In the failing branch of the example, the cause is `IOException`. There is no need to manually collect individual branch outcomes to conclude that the dashboard lacks required data. The default policy expresses the requirement that all must succeed.

### 5.1. `Subtask.get()` Does Not Replace the Waiting Step

Do not move `get()` before `join()` to wait on individual tasks. `Subtask.get()` is not a blocking wait operation like `Future.get()`. In owner code here, call it after joining and only when the task succeeded.

| Handle State | Meaning When Processing Outcomes |
| --- | --- |
| `SUCCESS` | Has a successful result retrievable with `get()` |
| `FAILED` | Has an error inspectable with `exception()` |
| `UNAVAILABLE` | No successful result or error is available via the handle at the time inspected; may relate to an incomplete task or a cancelled scope |

Calling `get()` at the wrong time or on a non-successful task throws `IllegalStateException`. States and access preconditions are specified in [JDK 27 `StructuredTaskScope.Subtask` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

In the dashboard example, normal completion of the default `join()` guarantees both branches succeeded, so the owner can read both handles immediately afterward. Do not generalize this guarantee to every custom `Joiner`.

## 6. Choosing a `Joiner` Based on Result Requirements

A `Joiner` determines when a task group has obtained its required outcome, whether to cancel remaining branches, and what `join()` returns.

### 6.1. Common Options in JDK 27

| Requirement | Choice | Result on Success |
| --- | --- | --- |
| Need all tasks to succeed, keep handles because results have different types | Default `open()`, or `Joiner.awaitAllSuccessfulOrThrow()` | `join()` returns `null`; read each handle afterward |
| Need all results of the same type | `Joiner.<T>allSuccessfulOrThrow()` | `join()` returns `List<T>` in fork order |
| Only need one task to succeed | `Joiner.<T>anySuccessfulOrThrow()` | `join()` returns the result of one successful branch and cancels branches no longer needed |

With the single-success option, one branch failing is not enough to conclude the whole group failed while another branch might still succeed. Nor is it a policy that picks whichever task finishes first regardless of success or failure.

Create a new `Joiner` for each scope. These objects participate in tracking a task group's progress; do not keep one instance to share across multiple requests. Policy details and return types are in [JDK 27 `Joiner` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

### 6.2. Example Collecting a List and Picking One Successful Result

Program `JoinerDemo.java`:

```java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerDemo {
    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        System.out.println(loadAllSections());
        System.out.println(loadFromAnySource());
    }

    private static List<String> loadAllSections()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {
            scope.fork(() -> "profile");
            scope.fork(() -> "settings");

            return scope.join();
        }
    }

    private static String loadFromAnySource()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(() -> {
                throw new IOException("primary unavailable");
            });
            scope.fork(() -> "mirror response");

            return scope.join();
        }
    }
}
```

Compile and run:

```shell
javac --enable-preview --release 27 -encoding UTF-8 JoinerDemo.java
java --enable-preview JoinerDemo
```

Expected output:

```text
[profile, settings]
mirror response
```

The first list follows fork order, even though the two branches may finish in a different order. In the second call, only one source succeeded, so the result is `mirror response`; the failure from the primary source does not automatically fail the whole group.

If multiple sources can succeed, do not write logic assuming a particular source always wins just because it was forked first. Policy selection must stem from business requirements on acceptable results.

## 7. Configuring Timeout Using the JDK 27 API

Scope configuration includes a thread factory, an optional name, and an optional timeout. The `with...` methods return a new configuration. When writing a configuration lambda, return the updated configuration, such as:

```java
config -> config.withName("dashboard-load")
                .withTimeout(Duration.ofSeconds(2))
```

The timeout starts when the scope opens. Owner work between `open` and `join` also counts toward this interval. See [`StructuredTaskScope.Configuration` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html).

### 7.1. Distinguishing Data-Source Errors from Timeouts

Program `TimeoutDemo.java` uses the policy requiring one successful result:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class TimeoutDemo {
    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow(),
                config -> config.withName("slow-source")
                        .withTimeout(Duration.ofMillis(100)))) {

            scope.fork(() -> {
                Thread.sleep(2_000);
                return "slow response";
            });

            System.out.println(scope.join());
        } catch (ExecutionException ex) {
            if (ex.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.out.println("request timed out");
            } else {
                throw ex;
            }
        }
    }
}
```

Using JDK 27:

```shell
javac --enable-preview --release 27 -encoding UTF-8 TimeoutDemo.java
java --enable-preview TimeoutDemo
```

When the timeout occurs before the task completes, the handling branch in the example prints:

```text
request timed out
```

With `Joiner.anySuccessfulOrThrow()` without a custom exception-mapping function, a timeout is represented by an `ExecutionException` whose cause is `StructuredTaskScope.CancelledByTimeoutException`. This is the cause type to check in the JDK 27 example; do not copy a timeout catch block verbatim from earlier preview examples. See [`CancelledByTimeoutException` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.CancelledByTimeoutException.html).

If you use a different `Joiner` or pass a custom exception-mapping function, re-read that policy's result and timeout contract. Not every `Joiner` throws the same exception in all timeout scenarios.

### 7.2. A Timeout Is Not a Hard Deadline Stopping All Code

The scope cancels incomplete work by interrupting the threads running subtasks. Tasks must cooperate with that signal. In the example, `Thread.sleep` can exit via `InterruptedException`, allowing the child branch to exit early.

If a library ignores interrupts or blocks in an operation lacking proper cancellation support, `close()` still has to wait. Thus, a 100 ms timeout does not guarantee the entire method returns within 100 ms. For proper real-world behavior, pair scope timeouts with timeouts and cancellation support in the I/O operations used.

Similarly, under a single-success policy, `join()` may already have a result while another branch is still finishing after receiving the cancellation signal. The `try` block is only exited completely after closing the scope.

## 8. Responsibilities of the Owner and Subtasks

### 8.1. The Owner Coordinates a Bounded Unit of Processing

Under the JDK 27 API in this article:

1. The owner opens the scope and forks the branches belonging to that processing unit.
2. The owner joins to obtain the outcome according to the policy.
3. The owner aggregates data or handles errors.
4. The scope is closed upon leaving `try`.

Do not fork more work after joining, and do not reuse a closed scope. If a subtask needs to split its own work, it can open its own scope for its branches, forming a nested relationship.

Do not return a `Subtask` outside expecting another caller to keep using the scope like a background scheduler. Useful return values are typically aggregated data such as `Dashboard`, a `List<String>`, or the chosen data-source result.

### 8.2. Subtasks Must Be Able to Exit When Cancelled

An I/O-bound task should use APIs with appropriate timeout or cancellation contracts. When `InterruptedException` can be propagated, declaring `throws` is a clear way for the task to exit instead of ignoring the signal.

For long-running CPU loops, check for interruption at reasonable points and exit early. The following example illustrates a method usable as a subtask:

```java
private static long computeTotal(int limit) throws InterruptedException {
    long total = 0;
    for (int i = 0; i < limit; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("computation cancelled");
        }
        total += i;
    }
    return total;
}
```

Do not catch `InterruptedException` and continue the loop as if nothing happened. If a boundary cannot propagate this exception, follow that layer's contract, which usually includes restoring the interrupt flag and terminating processing. Interrupt behavior depends on the active operation; refer to [JDK 27 `Thread` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html).

Cancelling a task also does not undo side effects already performed. If two branches write data or send requests to external systems, consistency requirements still need to be designed separately.

### 8.3. One Scope Ties to One Call Context

When combined with `ScopedValue`, a scope captures bindings at open time so subtasks inherit them. Place the scope inside the request context boundary and close the scope before leaving that boundary. Do not change bindings on the owner between opening the scope and forking and expect subtasks to pick up the new context arbitrarily.

The task group's lifetime ensures context data does not expire while child branches are still running. For projects using a framework's context-propagation mechanism, also verify that framework's integration contract.

## 9. Integrating into IDEs and Build Systems

To run JDK 27 code properly, the following layers must agree:

| Layer | What to Configure |
| --- | --- |
| Project JDK | Java 27 |
| Build compiler or Java toolchain | JDK 27, matching release/source, and preview enabled |
| Application JVM | Java 27 with `--enable-preview` |
| Test JVM loading preview-dependent code | Java 27 with `--enable-preview` |
| IDE language level | Java 27 and appropriate preview support |
| CI or application runtime environment | Same major release and required runtime flags |

Compiler configuration in Maven or Gradle and test-JVM configuration are two separate settings. An IDE may use its own configuration when running a single class directly; check the run configuration if terminal commands succeed while the IDE Run button fails.

`StructuredTaskScope` in the examples lives in `java.util.concurrent`, part of `java.base`. There is no need to look for a Maven dependency to import this class. If the class name is not recognized, first verify the JDK actually used for compilation and the API version.

When changing the JDK major release, update the toolchain, check API signatures, adjust result types and exception handling, and recompile all preview-dependent code. Changing only a version number in the launch command does not replace those steps.

## 10. Reading Errors to Identify the Root Cause

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Compiler reports preview API is disabled | Preview not enabled at compile step | Enable `--enable-preview` with the matching JDK source/release level |
| JVM reports preview not enabled or rejects preview class | Missing runtime flag or binary belongs to a different release | Use the matching major-release runtime, enable preview, and recompile if needed |
| Cannot find `open`, policy class, or exception type | Mixing documentation and JDK from different API generations | Open the API reference whose version number matches the toolchain |
| Wrong number of type parameters on `StructuredTaskScope` | Declaration taken from a different preview round | Check the signature for the exact JDK; `var` can be used when opening the scope |
| Cannot assign `join()` result | `Joiner` produces a different result type than assumed | Check type `R` of the chosen policy |
| `get()` throws `IllegalStateException` | Not yet joined or task has no successful result | Wait at the right point and read results only per the policy's contract |
| `WrongThreadException` | Calling a control operation from a non-owner thread | Keep fork, join, and close on the owner |
| Timeout configured yet method still has not exited | Subtask has not finished, `close()` is still waiting | Check interrupt responsiveness and I/O timeouts |
| Tests fail while application runs | Test process has a different JDK or runtime flags | Check the test Java toolchain and JVM options |

Exact message wording may vary by tool. What matters is distinguishing **preview configuration** errors, **API incompatibility** errors, and **task lifecycle** errors; each group has a different fix.

When applying this to a real request, write out the policy clearly before picking a `Joiner`: whether all branches or just one must succeed, what the return value is, which errors are propagated, and how tasks will respond when cancelled. Then align the implementation with the documentation for the exact JDK your project uses.