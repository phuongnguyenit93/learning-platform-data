# Configuring Preview and Re-evaluating the API When Moving to Another JDK Version

**Structured Concurrency** helps group subtasks related to a parent task into a single unit of work. The scope of the tasks is represented by `StructuredTaskScope`: the parent task opens the scope, forks subtasks, joins results, and closes the scope. If a subtask fails or the join policy reaches a termination condition, remaining tasks can be cancelled; the scope does not finish closing until child threads have finished.

In **Java 25**, Structured Concurrency remains a **fifth preview API**, under **JEP 505**. Therefore, source code must be compiled and run with `--enable-preview` on the exact JDK 25. This API continued changing in Java 26 and Java 27. By the JDK 28 branch, **JEP 543** finalized the feature with the API shape shaped in JDK 27; JDK 28 was still Early Access at the time of writing this article (27-11-2026).

This article belongs to the **Structured Concurrency** chapter of module `JAVA_VERSION_JAVA25`, focusing on how to configure preview in Java 25 and how to evaluate API changes when upgrading JDKs. The goal is to help you accurately identify the compiling/running version, understand why preview class files cannot be carried over to another JDK, and plan the migration from the Java 25 API to the current API.

> **Version note:** Examples with `--enable-preview` in this article are compiled and run using JDK 25. Do not treat these examples as default configurations for JDK 26/27/28. When switching JDKs, recompile using the target toolchain and adjust the API according to that version's JEP.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why Structured Concurrency in Java 25 still requires a preview flag.
2. Configure `javac`, `java`, Maven, Gradle, test runners, and IDEs to use preview consistently.
3. Distinguish `--enable-preview` from `--release`, `--source`, and `--target`.
4. Understand compatibility limits of class files compiled with preview features.
5. Properly use the Java 25 API: `StructuredTaskScope.open`, `fork`, `join`, `Subtask`, and `Joiner`.
6. Identify API changes across JDK 25, 26, 27, and JDK 28.
7. Adjust exception handling, custom `Joiner` implementations, timeouts, and generic types when upgrading.
8. Design CI pipelines that verify the exact JDK compiler and runtime.
9. Decide when to keep experimenting with preview and when to move to the finalized API.

## 2. What Problem Does Structured Concurrency Solve?

A request often needs to call multiple independent data sources: user profile, orders, limits, and recommendations. If isolated threads or `Future`s are used, code must manually manage waiting, cancelling, and collecting results. When the parent request fails or times out, child tasks may keep running if not properly cancelled.

Structured Concurrency creates a parent–child relationship with an explicit scope:

- The parent task opens a scope.
- The parent task forks subtasks within that scope.
- Subtasks run concurrently, on virtual threads by default.
- The parent task joins according to the scope's policy.
- The scope closes and waits for subtasks to finish before control flow leaves the `try` block.

```mermaid
flowchart TD
    A["Request handler (owner thread)"] --> B["Open StructuredTaskScope"]
    B --> C["fork: load profile"]
    B --> D["fork: load orders"]
    B --> E["fork: load limits"]
    C --> F["Subtask result"]
    D --> G["Subtask result"]
    E --> H["Subtask result"]
    F --> I["join according to Joiner"]
    G --> I
    H --> I
    I --> J["Build response"]
    J --> K["close scope"]
    K --> L["All child threads have terminated"]
```

### 2.1. Important Guarantees

| Rule | Meaning |
|---|---|
| Scope has an owner thread | Only the thread that opened the scope may call `fork`, `join`, and `close` |
| Child tasks stay within scope | Their lifecycles are tied to the parent operation |
| Join applies a policy | Wait for all to succeed, take first successful result, or custom policy |
| Cancellation propagates to subtasks | Incomplete threads are interrupted when the scope is cancelled |
| Close waits for child threads to finish | The parent task does not leave the scope while child threads are still running |
| Scoped Values are inherited | Active bindings are propagated into subtasks per scope rules |

Subtasks must respond to interruption. If a subtask gets stuck in an uninterruptible operation or ignores interrupts, `close()` can wait a very long time. Structured Concurrency does not automatically turn an uncancellable I/O call into a cancellable one.

### 2.2. When Should It Be Used?

Suitable when a parent operation needs a group of subtasks with a shared lifecycle, for example:

- A request needs to call multiple services concurrently and then aggregate results.
- A task needs to query multiple replicas and accept the first result or reach a quorum.
- A workflow has parallel steps that need to cancel the rest if one branch fails.
- A task needs to propagate immutable context through a task tree, combined with `ScopedValue`.

Do not use a scope to create background jobs that outlive the request that created them. For work that must continue after the request finishes, use a job queue, scheduler, or background processor with its own lifecycle.

## 3. Why Is Structured Concurrency in Java 25 Still Preview?

Structured Concurrency is a new library API in `java.util.concurrent`. Java 25 placed this API in its fifth preview via **JEP 505**. Preview means an API already has an implementation for experimentation and feedback, yet its contract is not committed to stability.

A preview feature may:

- Be kept as-is and become permanent.
- Be adjusted and re-previewed in the next JDK release.
- Undergo significant changes to types, methods, or exceptions.
- Be withdrawn from a future JDK release.

In Java 25, `StructuredTaskScope`, `StructuredTaskScope.Joiner`, `StructuredTaskScope.Subtask`, `Configuration`, and preview exceptions are all marked as preview APIs. The feature is not enabled automatically by default.

### 3.1. Version History to Know

| JDK | JEP | Structured Concurrency Status | What to Remember |
|---|---|---|---|
| JDK 21 | JEP 453 | First Preview | Early class-based API with shutdown policies |
| JDK 22 | JEP 462 | Second Preview | API continued being tested |
| JDK 23 | JEP 480 | Third Preview | Continued refinement |
| JDK 24 | JEP 499 | Fourth Preview | Still in preview phase |
| **JDK 25** | **JEP 505** | **Fifth Preview** | API switched to interface-based `StructuredTaskScope`, `open` factory, and `Joiner` |
| JDK 26 | JEP 525 | Sixth Preview | Adjusted `Joiner` results and timeout callbacks |
| JDK 27 | JEP 533 | Seventh Preview | Added exception type `R_X`, changed exception/timeout, and added `open` overload |
| JDK 28 | JEP 543 | Final integrated into JDK 28 branch | Same API shape as JDK 27; preview status removed |

Do not take old examples from JDK 21–24 previews and use them directly in Java 25. Types such as `ShutdownOnFailure`/`ShutdownOnSuccess` belong to earlier API rounds. With Java 25, start from `StructuredTaskScope.open()` and `Joiner`.

### 3.2. Current Status

As of 27-11-2026:

- JDK 25: Structured Concurrency is fifth preview.
- JDK 26: sixth preview.
- JDK 27: seventh preview.
- JDK 28: JEP 543 has been integrated to finalize the API; JDK 28 is still in Early Access, not yet a GA release.

When JDK 28 GA ships, re-check the release notes and API docs of the exact deployed build. Do not use an ad-hoc API build to claim all released JDK 28 vendors/builds share the exact same status.

## 4. Configuring Preview with javac and java on JDK 25

To use a preview API, preview must be enabled at **both compile time and runtime**.

### 4.1. Checking the Toolchain

Verify `java` and `javac` point to JDK 25:

```bash
java --version
javac --version
```

The output must indicate both tools belong to JDK 25. In CI, also verify `JAVA_HOME` or the build tool's toolchain configuration; do not rely solely on the Java version displayed in an interactive terminal.

### 4.2. Compiling

Suppose the source is at `src/main/java/example/ParallelProfile.java`:

```bash
javac --enable-preview --release 25 \
      -d out \
      src/main/java/example/ParallelProfile.java
```

Meaning:

- `--enable-preview`: allows the compiler to accept preview features of the current JDK.
- `--release 25`: compiles targeting Java SE 25 and Java 25 APIs.
- `-d out`: writes class files into the `out` directory.

When using preview, the release must match the JDK providing the preview feature. You cannot use JDK 28's `javac` with `--enable-preview --release 25` to recompile the Java 25 preview API. Use a JDK 25 toolchain for Java 25 preview sources.

### 4.3. Running

```bash
java --enable-preview -cp out example.ParallelProfile
```

If running an application packaged as a JAR:

```bash
java --enable-preview -jar app.jar
```

The runtime also requires `--enable-preview`. Enabling the flag only at compile time is insufficient. When running a class file that depends on a preview feature without preview enabled, the JVM refuses to load or execute that class file.

### 4.4. Enabling Preview Warnings

You can ask the compiler for detailed preview warnings:

```bash
javac --enable-preview --release 25 -Xlint:preview \
      -d out \
      src/main/java/example/ParallelProfile.java
```

Warnings help locate where source code uses preview APIs. Keep warnings enabled in CI so the development team knows which code depends on preview features.

## 5. Configuring Preview in Maven

Use the Maven compiler plugin to pass `--release 25` and `--enable-preview` to the compiler. The test JVM also needs preview enabled.

Example configuration snippet in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <release>25</release>
                <compilerArgs>
                    <arg>--enable-preview</arg>
                    <arg>-Xlint:preview</arg>
                </compilerArgs>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Run tests:

```bash
./mvnw clean verify
```

Notes:

- The Maven process, compiler toolchain, and test runtime must use JDK 25.
- `maven-compiler-plugin` must support the JDK in use.
- Surefire and Failsafe run tests in separate JVMs; add `--enable-preview` to the runtime of those plugins.
- If using other plugins to run the application, configure preview on that plugin's JVM or launch with the corresponding flag.
- Do not put `--enable-preview` unconditionally into configs for all JDKs. When migrating to a JDK with the final API, remove the flag after updating source code and tests.

## 6. Configuring Preview in Gradle

Example using Groovy DSL in `build.gradle`:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
    options.compilerArgs.add("--enable-preview")
    options.compilerArgs.add("-Xlint:preview")
}

tasks.withType(Test).configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType(JavaExec).configureEach {
    jvmArgs("--enable-preview")
}
```

Run:

```bash
./gradlew clean test
```

With Kotlin DSL (`build.gradle.kts`), the equivalent configuration is:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
    options.compilerArgs.add("--enable-preview")
    options.compilerArgs.add("-Xlint:preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
```

Also check tasks running integration tests, the application plugin, or custom `JavaExec` tasks. A valid `Test` configuration does not automatically enable preview for every JVM launched by other plugins.

## 7. Structured Concurrency Example Accurate to the Java 25 API

The following example loads a profile and order list concurrently. Both results are required to build the response.

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

record UserProfile(String name) {}
record Order(String id) {}
record ProfileResponse(UserProfile user, List<Order> orders) {}

public class ParallelProfile {

    static UserProfile findUser(String userId) {
        // Replace with actual service call.
        return new UserProfile("Duke");
    }

    static List<Order> findOrders(String userId) {
        // Replace with actual service call.
        return List.of(new Order("order-1001"));
    }

    static ProfileResponse load(String userId)
            throws InterruptedException {

        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> findUser(userId));
            var orders = scope.fork(() -> findOrders(userId));

            // Default policy: wait for all to succeed,
            // cancel scope if one subtask fails.
            scope.join();

            return new ProfileResponse(user.get(), orders.get());
        } catch (StructuredTaskScope.FailedException e) {
            throw new IllegalStateException(
                "Unable to load complete profile data",
                e.getCause()
            );
        }
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println(load("user-42"));
    }
}
```

Compile and run with JDK 25:

```bash
javac --enable-preview --release 25 -d out ParallelProfile.java
java --enable-preview -cp out ParallelProfile
```

### 7.1. Lifecycle Explanation

1. `StructuredTaskScope.open()` creates a scope and sets the current thread as the owner.
2. Each `fork` starts a subtask on a new thread; a virtual thread by default.
3. `join()` waits per the default `Joiner` policy.
4. If all succeed, `Subtask.get()` retrieves results after joining.
5. If one subtask fails, the default policy cancels the scope and `join()` reports `FailedException`.
6. Upon leaving `try`, `close()` ensures child threads have finished.

### 7.2. Subtasks Must Respond to Interruption

A subtask should stop quickly when interrupted. For I/O calls, use timeout/cancellation-capable APIs; do not swallow `InterruptedException`.

Example handling interruption in a task:

```java
static Result callRemote() throws InterruptedException {
    try {
        return remoteClient.call();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw e;
    }
}
```

If the called API throws `InterruptedException`, preserve the interrupt status when converting or handling the exception per application contract. Do not write loops that ignore interrupts, as the scope may fail to close within a reasonable time.

## 8. Joiner in Java 25

Java 25 uses `StructuredTaskScope.Joiner<T,R>` to define the completion policy and return type of `join()`. This is a composition-based design: the scope accepts a joiner rather than requiring subclassing for each policy.

Some factory methods in Java 25:

| Joiner | Behavior | Return Value from `join()` |
|---|---|---|
| `awaitAllSuccessfulOrThrow()` | Waits for all subtasks to succeed; cancels scope on error | `null` |
| `allSuccessfulOrThrow()` | Waits for all subtasks to succeed; cancels scope on error | `Stream<Subtask<T>>` |
| `anySuccessfulResultOrThrow()` | Stops when one subtask succeeds; cancels remaining subtasks | First successful result |
| `awaitAll()` | Waits for all to complete; does not cancel just because one subtask fails | `null` |
| `allUntil(predicate)` | Cancels when predicate on completed subtask returns `true` | `Stream<Subtask<T>>` |

Example collecting same-type results with `allSuccessfulOrThrow()` in Java 25:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

static List<String> searchAll(List<String> terms)
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow())) {

        terms.forEach(term -> scope.fork(() -> search(term)));

        // Java 25: join returns Stream<Subtask<String>>.
        return scope.join()
                    .map(StructuredTaskScope.Subtask::get)
                    .toList();
    }
}
```

Create a new `Joiner` for each scope. Do not share a stateful joiner across multiple scopes. `onComplete` callbacks can be invoked concurrently from multiple threads, so custom joiners must be thread-safe. Keep business logic in the code calling the scope; joiners should focus on completion policy and result aggregation.

## 9. Configuring Scope Name, Thread Factory, and Timeout in Java 25

Java 25 allows passing a configuration function into the `open` factory. The default configuration creates unnamed virtual threads and sets no timeout.

Example setting scope name and timeout:

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow(),
        config -> config
            .withName("profile-page")
            .withTimeout(Duration.ofSeconds(2)))) {

    var user = scope.fork(() -> findUser("user-42"));
    var orders = scope.fork(() -> findOrders("user-42"));

    scope.join();

    return new ProfileResponse(user.get(), orders.get());
}
```

Scope names support observability and management. Timeouts start when the scope is opened. In Java 25, a timeout cancels the scope and `join()` throws `StructuredTaskScope.TimeoutException` if the timeout expires before or during join.

Timeouts do not guarantee every subtask stops immediately. Child threads still need to respond to interrupts; `close()` waits for them to finish.

## 10. API Differences from Java 25 to Java 26

JDK 26 continued Structured Concurrency via **JEP 525 — Sixth Preview**. The scope and joiner model remained, while some return types and API names changed.

### 10.1. Changes to Address

| Java 25 (JEP 505) | Java 26 (JEP 525) | Upgrade Impact |
|---|---|---|
| `Joiner.allSuccessfulOrThrow()` returns `Stream<Subtask<T>>` | Returns `List<T>` | Drop `.map(Subtask::get).toList()`; result is already a list |
| `Joiner.anySuccessfulResultOrThrow()` | Renamed to `Joiner.anySuccessfulOrThrow()` | Update factory method name |
| `Joiner` has no dedicated timeout callback | Adds `onTimeout()` | Custom joiners can handle scope timeouts |
| `TimeoutException` still used | `TimeoutException` remains | Handle callbacks and partial results per new contract |
| `Joiner<T,R>` | Still `Joiner<T,R>` | No third generic exception parameter yet |

Java 25 example:

```java
var results = scope.join()
    .map(StructuredTaskScope.Subtask::get)
    .toList();
```

Java 26 equivalent, where `allSuccessfulOrThrow()` directly returns a list of results:

```java
List<String> results = scope.join();
```

This is a source-level change. Do not just swap the runtime JDK while keeping Java 25 preview class files; recompile with JDK 26 and JDK 26's preview flag.

### 10.2. Timeout Callback in Java 26

Java 26 adds `Joiner.onTimeout()`. This callback is invoked when the scope timeout expires before or while `join()` is waiting. The Joiner can process data already completed before the deadline or throw `TimeoutException` per contract.

If a custom joiner needs to return partial results, explicitly determine:

- Which subtasks completed before the deadline.
- Which subtasks lack results.
- Whether partial results are valid for business logic.
- Whether the caller needs to distinguish timeout from subtask errors.

Do not turn a timeout into a fake success by returning an incomplete list with no status indicating a partial result.

## 11. API Differences from Java 26 to Java 27

JDK 27 continued Structured Concurrency via **JEP 533 — Seventh Preview**. This was a more significant change to exception typing and timeouts.

### 11.1. Third Generic Parameter R_X

In Java 25/26:

```text
StructuredTaskScope<T, R>
StructuredTaskScope.Joiner<T, R>
```

From Java 27 onward, the API adds the generic parameter `R_X extends Throwable` to describe the exception type that `join()` may throw:

```text
StructuredTaskScope<T, R, R_X extends Throwable>
StructuredTaskScope.Joiner<T, R, R_X extends Throwable>
```

This lets custom joiners declare their own checked exceptions. Both the result type and failure type of `join()` are represented in the type system, instead of wrapping all custom errors in a general preview exception.

### 11.2. Exceptions When a Subtask Fails

| Java 25/26 | Java 27 |
|---|---|
| Default joiner throws `StructuredTaskScope.FailedException` | Default throwing joiner throws `ExecutionException` |
| `FailedException.getCause()` holds subtask failure | `ExecutionException.getCause()` holds subtask failure |
| Custom `Joiner.result()` may throw `Throwable`, wrapped by `FailedException` | `R_X` allows declaring specific exceptions; custom joiner can throw its declared type |

When moving to JDK 27, change `catch (StructuredTaskScope.FailedException)` to handle the exception appropriate for the joiner used—typically `ExecutionException` for default throwing joiners. If using a custom joiner, read the `R_X` type declared by the joiner; do not assume every error is `ExecutionException`.

### 11.3. Timeout Changes

| Java 25/26 | Java 27 |
|---|---|
| `StructuredTaskScope.TimeoutException` | This exception removed |
| `Joiner.onTimeout()` | Replaced with abstract method `Joiner.timeout()` |
| Timeouts usually represented by dedicated preview exception | `CancelledByTimeoutException` used as cause in default error path |
| Custom joiner handles timeout via `onTimeout` callback | Custom joiner implements `timeout()` and declares error type via `R_X` |

JDK 27 also removed `Joiner.awaitAll()`. If code uses `awaitAll`, re-evaluate the goal: waiting for tasks with side effects, collecting results, or handling fan-in. Choose a still-supported joiner and re-verify semantics when a subtask fails.

### 11.4. Scope Configuration Overload

JDK 27 adds the `open(UnaryOperator<Configuration>)` overload, allowing scope configuration without passing an explicit joiner:

```java
try (var scope = StructuredTaskScope.open(
        config -> config
            .withName("profile-page")
            .withTimeout(Duration.ofSeconds(2)))) {

    var user = scope.fork(() -> findUser("user-42"));
    var orders = scope.fork(() -> findOrders("user-42"));

    scope.join();
    return new ProfileResponse(user.get(), orders.get());
}
```

This is a JDK 27 preview API; when moving to JDK 27, compile with JDK 27 using the preview flag and check the exact exception types of `join()`.

## 12. JDK 28: Structured Concurrency Is Finalized

**JEP 543 — Structured Concurrency** was integrated into the JDK 28 branch to take the API out of preview status. The final API shape retains the shape established in JDK 27; finalization did not introduce another round of source API changes.

When using a JDK 28 build containing JEP 543:

- `StructuredTaskScope` is no longer a preview API.
- `Joiner` and related components no longer require preview flags.
- Do not pass `--enable-preview` when compiling/running solely to use Structured Concurrency.
- Use the generic `R_X`, exception typing, and timeout API following the JDK 27 shape.
- Recompile source code with JDK 28; do not reuse preview class files from JDK 25–27.

Example of the final API shape on JDK 28:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static ProfileResponse load(String userId)
        throws InterruptedException, ExecutionException {

    try (var scope = StructuredTaskScope.open()) {
        var user = scope.fork(() -> findUser(userId));
        var orders = scope.fork(() -> findOrders(userId));

        scope.join();

        return new ProfileResponse(user.get(), orders.get());
    }
}
```

This example uses the default joiner; if a subtask fails, `join()` throws `ExecutionException`. If the application uses a custom joiner, declare `R_X` and the corresponding concrete exception type. With JDK 28 GA, confirm signatures against the Java SE 28 API docs of the exact vendor/build before completely removing preview configuration from pipelines.

## 13. Quick Comparison Table Java 25–28

| Component | JDK 25 | JDK 26 | JDK 27 | JDK 28 |
|---|---|---|---|---|
| JEP | 505 | 525 | 533 | 543 |
| Status | Preview 5 | Preview 6 | Preview 7 | Final integrated |
| `StructuredTaskScope` generics | `<T,R>` | `<T,R>` | `<T,R,R_X>` | `<T,R,R_X>` |
| `Joiner` generics | `<T,R>` | `<T,R>` | `<T,R,R_X>` | `<T,R,R_X>` |
| `allSuccessfulOrThrow()` | `Stream<Subtask<T>>` | `List<T>` | `List<T>` | `List<T>` |
| First-success joiner | `anySuccessfulResultOrThrow()` | `anySuccessfulOrThrow()` | `anySuccessfulOrThrow()` | `anySuccessfulOrThrow()` |
| Default exception | `FailedException` | `FailedException` | `ExecutionException` | `ExecutionException` |
| Timeout callback | None | `onTimeout()` | `timeout()` | `timeout()` |
| Timeout exception | `TimeoutException` | `TimeoutException` | `CancelledByTimeoutException` as cause | `CancelledByTimeoutException` as cause |
| `Joiner.awaitAll()` | Present | Present | Removed | Not present |
| `open(config)` without joiner | Not present | Not present | Present | Present |
| `--enable-preview` | Required | Required | Required | Not needed for Structured Concurrency |

This table summarizes the most important source-level changes for migration. When upgrading libraries or JDK vendors, still read the API docs and release notes of the specific build.

## 14. Process for Evaluating the API When Upgrading JDK

Do not upgrade the JDK merely by changing `JAVA_HOME` and rerunning the application. For preview APIs, inspect the compiler, bytecode, runtime, dependencies, and semantics.

### 14.1. Step 1 — Record the Baseline

Before upgrading, document:

- JDK vendor and full version.
- JEP/preview round currently used by the code.
- Compiler flags (`--release`, `--enable-preview`).
- Runtime flags for application, tests, and integration tests.
- Preview classes/APIs in use.
- Custom `Joiner`s, timeouts, exception handling, and how subtasks are cancelled.
- Existing concurrency, timeout, cancellation, and failure test suite.

### 14.2. Step 2 — Read JEPs and API Diffs

For each upgrade:

1. Read the JEP for the new preview or the finalization JEP.
2. Read the API docs for `StructuredTaskScope`, `Joiner`, `Subtask`, `Configuration`, and exceptions.
3. Compare method signatures, generic parameters, return types, and checked exceptions.
4. Read release notes and migration guides.
5. Find every location in source code using the preview API via IDE or code search.

Do not read only the JEP title. Many changes directly affect error handling and timeouts, even though the overall purpose of the API stays the same.

### 14.3. Step 3 — Compile with the Target JDK

For JDK 26/27 preview, use the exact toolchain version:

```bash
javac --enable-preview --release 26 -d out-26 src/main/java/example/*.java
java --enable-preview -cp out-26 example.Main
```

When moving to JDK 27, replace `26` with `27` and update the API before compiling. With JDK 28 containing final JEP 543, remove the preview flag after adapting code to the final API.

### 14.4. Step 4 — Test Semantics, Not Just Compilation

At minimum, test:

- Single subtask succeeds and all succeed.
- One subtask fails while siblings are still running.
- Multiple subtasks fail almost simultaneously.
- Timeout occurs before join and during join.
- Owner thread is interrupted.
- Subtasks responding and not responding to interrupts.
- Nested scopes.
- `ScopedValue` bindings inherited into subtasks.
- Custom `Joiner` whose state is accessed concurrently.
- Scope closing when tasks remain incomplete.

Successful compilation only proves source code matches API signatures. It does not prove cancellation, timeout, and exception behaviors remain correct for business requirements.

### 14.5. Step 5 — Evaluate Runtime and Observability

Check:

- Whether thread dumps show the expected scope/task tree.
- Whether timeouts properly stop downstream calls.
- Whether zero child threads continue running after the request finishes.
- Whether latency and resource usage show no abnormal spikes.
- Whether logs/metrics distinguish subtask failures, timeouts, and interruptions.
- Whether APM agents, profilers, and frameworks support the target JDK.

### 14.6. Step 6 — Remove Preview Flags at the Right Time

Remove `--enable-preview` only when the target runtime provides the final API and the source has been updated to that API. When moving from Java 27 to JDK 28 final, recompile all source and test suites; do not retain old preview class files in artifacts.

## 15. Common Pitfalls When Configuring Preview and Upgrading

| Symptom | Cause | Resolution |
|---|---|---|
| Compiler reports preview feature disabled | Missing `--enable-preview` at compile time | Add flag to compiler |
| Runtime rejects preview class | Missing `--enable-preview` at runtime | Add flag to JVM runtime of the same version |
| Java 25 preview class fails on JDK 26 | Preview class files are tied to the compiled release | Recompile with JDK 26 and update API |
| `--enable-preview` cannot be used with `--release 25` on newer JDK | Preview is only enabled for the current compiler's release | Use JDK 25 toolchain for preview 25 |
| Maven compiles, yet Surefire fails | Test JVM lacks preview flag | Configure `argLine` for Surefire/Failsafe |
| Gradle tests fail even though compile succeeds | Test/JavaExec tasks lack preview flag | Configure JVM args on each task |
| Cannot find `FailedException` when moving to JDK 27 | API moved to new exception typing | Use `ExecutionException` or appropriate `R_X` exception |
| `join()` no longer returns the old type | `Joiner.allSuccessfulOrThrow()` changed from stream to list in JDK 26 | Update result handling |
| Cannot find `anySuccessfulResultOrThrow()` | Factory method renamed in JDK 26 | Use `anySuccessfulOrThrow()` |
| Custom Joiner fails to compile on JDK 27 | New third generic `R_X` and `timeout()` | Update type parameters and callbacks |
| `TimeoutException` no longer exists in JDK 27 | Timeout API changed | Handle `CancelledByTimeoutException` via cause |
| Scope takes a very long time to close | Subtask does not respond to interrupts or is stuck in I/O | Design cancellation/timeout for underlying calls |
| Tests pass yet requests still hang | Tests do not cover cancellation and close semantics | Add realistic interruption/timeout tests |

## 16. Code Organization Strategy While the API Remains Preview

If an application must evaluate Structured Concurrency on Java 25, isolate the preview dependency so migration does not ripple across the entire codebase.

One organizational structure:

```text
application/
  profile/
    ProfileService.java
    ProfileDataSource.java
  concurrency/
    ProfileTaskCoordinator.java
    StructuredConcurrencyAdapter.java
    SequentialCoordinator.java
```

`ProfileService` calls a coordination abstraction. The Java 25 adapter uses `StructuredTaskScope`; another adapter can use `ExecutorService` or an implementation matching the target JDK. When the final API arrives, only the adapter needs to be swapped and the contract verified.

Do not expose `StructuredTaskScope`, `Joiner`, or `Subtask` in the public API of shared libraries if consumers cannot guarantee the same preview JDK. Public APIs should use stable application types like records, interfaces, and custom exceptions.

This limits migration blast radius; it does not turn a preview API into a stable API.

## 17. Checklist Before Enabling Preview in CI or Deployment Environments

- [ ] JDK compiler and runtime match the exact same release.
- [ ] `javac` uses `--enable-preview --release 25`.
- [ ] Runtime uses `--enable-preview`.
- [ ] Maven Surefire/Failsafe or Gradle Test/JavaExec are configured accordingly.
- [ ] IDE uses the exact JDK 25 and has preview enabled.
- [ ] CI logs explicitly print `java --version` and `javac --version`.
- [ ] Source does not use Structured Concurrency APIs from older previews.
- [ ] Custom Joiners are thread-safe.
- [ ] Subtasks respond to interruption.
- [ ] Tests cover failures, cancellation, timeouts, and nested scopes.
- [ ] Plan in place to update source when the next JDK preview changes the API.
- [ ] Rollback plan in place if the new API alters semantics or performance.
- [ ] Do not publish preview-dependent artifacts as stable libraries for consumers on arbitrary JDKs.

## 18. Acceptance Matrix

| Code | Scenario | Expected Result |
|---|---|---|
| SC-PRE-01 | Verify `java --version` and `javac --version` are JDK 25 | Compiler/runtime match release |
| SC-PRE-02 | Compile with `--enable-preview --release 25` | Source using StructuredTaskScope compiles |
| SC-PRE-03 | Compile without `--enable-preview` | Compiler rejects preview API |
| SC-PRE-04 | Run preview class with `--enable-preview` | JVM loads and runs class |
| SC-PRE-05 | Run preview class without flag | JVM rejects preview-dependent class |
| SC-PRE-06 | Maven compile and Surefire | Both compiler and test JVM have preview enabled |
| SC-PRE-07 | Gradle compile and Test | Both JavaCompile and test runtime have preview enabled |
| SC-PRE-08 | Fork two subtasks and join | Scope returns expected result |
| SC-PRE-09 | One subtask fails | Scope applies cancellation policy and reports failure properly |
| SC-PRE-10 | Scope timeout | Subtasks are interrupted and timeout outcome is handled |
| SC-PRE-11 | Subtask ignores interrupts | Observe that close may be delayed |
| SC-PRE-12 | Scoped Value bound on owner | Subtasks inherit binding per rules |
| SC-PRE-13 | Custom Joiner runs concurrently | No race conditions |
| SC-PRE-14 | Move JDK 25 to JDK 26 | Update return types, joiner name, and timeout callback |
| SC-PRE-15 | Move JDK 26 to JDK 27 | Update `R_X`, exceptions, and timeout API |
| SC-PRE-16 | Move JDK 27 to JDK 28 final | Recompile and remove preview flag |
| SC-PRE-17 | Inspect artifacts after upgrade | No preview class files from older releases remain |
| SC-PRE-18 | Run integration tests on target JDK | Cancellation, timeout, and close match semantics |

## 19. Capstone Practice Exercises

### Exercise A — Configure Java 25 Preview

Create a small application using `StructuredTaskScope.open()` and two child tasks.

1. Verify JDK 25.
2. Compile with `javac --enable-preview --release 25`.
3. Run with `java --enable-preview`.
4. Remove the compile flag and record the error.
5. Keep the compile flag but remove the runtime flag and record the error.
6. Add equivalent configuration to Maven or Gradle.

**Deliverable:** source, compile/run commands, compiler logs, and tests.

### Exercise B — Evaluate Differences Between Java 25 and Java 26

Use `Joiner.allSuccessfulOrThrow()` to collect results from multiple subtasks.

1. Compile Java 25 and note the `Stream<Subtask<T>>` type.
2. Switch toolchain to JDK 26 preview.
3. Update code to use `List<T>`.
4. Rename `anySuccessfulResultOrThrow()` to `anySuccessfulOrThrow()`.
5. Try a custom timeout handler using `onTimeout()`.

**Deliverable:** source diff and tests verifying results.

### Exercise C — Evaluate Differences Between Java 26 and Java 27

1. Switch to JDK 27 preview.
2. Update `StructuredTaskScope` and `Joiner` with generic `R_X`.
3. Migrate default error handling from `FailedException` to `ExecutionException`.
4. Migrate the `onTimeout()` callback to `timeout()`.
5. Handle `CancelledByTimeoutException` via cause.
6. Replace `Joiner.awaitAll()` if code uses it.

**Deliverable:** source diff, exception tests, and timeout tests.

### Exercise D — Migrate to JDK 28 Final

Use a JDK 28 build containing JEP 543:

1. Recompile source against the final API.
2. Remove `--enable-preview` from compile/test/runtime.
3. Verify no old preview imports or exceptions remain.
4. Run the entire concurrency test suite.
5. Record the JDK vendor/build and verified API docs.

**Deliverable:** build log, test report, and list of migration changes.

### Exercise E — Verify Real Cancellation

Create two subtasks: one task finishing quickly, and one task waiting on interruptible I/O or sleep. Make the fast task fail so the scope cancels the remaining task. Check scope close duration, thread states, and how the application logs cancellation reasons. Afterward, replace the slow task with a call that ignores interruption to observe the risk of delayed close in a controlled test environment.

## 20. Self-Assessment Questions

1. Why does Structured Concurrency in Java 25 still require a preview flag?
2. Why must preview be enabled at both compile time and runtime?
3. Does `--enable-preview` allow compiling Java 25 preview code with a JDK 28 compiler?
4. Why should preview class files from one release not be reused on the next release?
5. What roles do `StructuredTaskScope.open()` and `fork()` play?
6. What is the owner thread and why may only the owner control the scope?
7. How does `join()` differ from `close()`?
8. Why must subtasks respond to interruption?
9. How does `Joiner` in Java 25 change the API design compared to older previews?
10. Why did `allSuccessfulOrThrow()` change from `Stream<Subtask<T>>` to `List<T>` in Java 26?
11. What name did `anySuccessfulResultOrThrow()` change to in Java 26?
12. What problem did JDK 27 add the generic `R_X` to solve?
13. Why was `FailedException` replaced by `ExecutionException` on the default joiner in JDK 27?
14. In which versions do `onTimeout()` and `timeout()` differ?
15. Why must `CancelledByTimeoutException` be checked in JDK 27?
16. What did JEP 543 change when Structured Concurrency was finalized in JDK 28?
17. When should `--enable-preview` be removed from Maven/Gradle?
18. Why should preview APIs be isolated behind an adapter instead of exposed in a library's public API?

**Completion criteria:** You can configure Structured Concurrency preview on the exact JDK 25, compile and run examples, understand source-level changes through JDK 26/27, and follow a process to migrate to JDK 28 final without reusing old preview class files or missing changes to exceptions, timeouts, and `Joiner` results.

## 21. Official Sources

- [OpenJDK JEP 505 — Structured Concurrency (Fifth Preview, JDK 25)](https://openjdk.org/jeps/505)
- [OpenJDK JEP 525 — Structured Concurrency (Sixth Preview, JDK 26)](https://openjdk.org/jeps/525)
- [OpenJDK JEP 533 — Structured Concurrency (Seventh Preview, JDK 27)](https://openjdk.org/jeps/533)
- [OpenJDK JEP 543 — Structured Concurrency (JDK 28)](https://openjdk.org/jeps/543)
- [Oracle Java SE 25 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html)
- [Oracle Java SE 25 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle Java SE 25 — StructuredTaskScope.Joiner API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Oracle Java SE 26 — StructuredTaskScope.Joiner API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Oracle Java SE 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle JDK 25 Release Notes — Structured Concurrency (Fifth Preview)](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html)
- [Oracle JDK 26 Release Notes — Structured Concurrency (Sixth Preview)](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [Oracle JDK 27 Release Notes — Structured Concurrency (Seventh Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [OpenJDK core-libs-dev — JEP 543 implementation and finalization discussion](https://www.mail-archive.com/core-libs-dev@openjdk.org/msg75711.html)

**Key takeaway:** On Java 25, Structured Concurrency remains preview, so `--enable-preview` must be enabled at both compiler and runtime with JDK 25. When upgrading, read the API diff for each JEP: Java 26 changes return types and the timeout callback, Java 27 changes exception typing and the timeout contract, and JDK 28 finalizes the API following the JDK 27 shape. Always recompile with the target toolchain and re-run cancellation, timeout, and failure tests before rolling out broadly.
