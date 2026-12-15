# Migrating Java 22 Examples to a Target JDK and Managing `--enable-preview` Requirements

## 1. Identify the Target Before Migrating Code

In the **Structured Concurrency** chapter of the `JAVA_VERSION_JAVA22` module, reading Java 22 examples helps understand the origin of this task-organization style. When applying it to modern Java, you must migrate both **the API contract** and **compilation and runtime configuration**.

This article chooses **JDK 27 as the illustrative target**, per reference documentation dated 2026-11-25. Structured Concurrency in JDK 27 is still in its **seventh preview**, under JEP 533. Do not infer that the API is finalized merely because it has appeared across many releases. [Oracle: Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).

If your project selects a different JDK, use the Javadoc for that exact version. The `27` numbers in this article go with the JDK 27 API; simply replacing them with `25` or `26` does not produce a valid migration.

Two tasks must be kept distinct:

| Task | Questions to Answer |
| --- | --- |
| Migrating source code | How have type names, methods, policies, results, and exceptions changed? |
| Managing preview | Which compiler and JVMs need preview enabled, and which JDK is used? |

An example is only completely migrated when both parts are right.

## 2. Preview Is Tied to a JDK Version

To compile code using preview features of version `N`, run the JDK `N` compiler with `--enable-preview` and `--release N` or `-source N`. At runtime, the JVM must also have preview enabled. Enabling it in the compiler does not enable it for the process running the program. [Oracle: Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html).

For this article's target:

```text
Code migrated to JDK 27 API
    → JDK 27 javac + --release 27 + --enable-preview
    → new bytecode
    → JDK 27 JVM + --enable-preview
```

Do not run JDK 27 `javac` with `--enable-preview --release 22` expecting it to reproduce Java 22's preview features. Being able to target an older Java release via `--release` does not imply support for older preview APIs. [Oracle: javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

### Why Must You Recompile?

Class files relying on preview features are tagged with minor version `65535`. A Java 27 JVM only accepts Java 27's own preview format when preview is enabled; it will not load preview class files from an older release just by passing that flag. Thus, a JAR containing Java 22 preview bytecode does not become a JDK 27 application simply by changing the launch command. [JVMS 27, §4.1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1).

Keep the source code, update it to the target API, and rebuild the artifact. When diagnosing errors, distinguish bytecode that is too new for the active JVM from preview bytecode that has the wrong version or is not permitted to load.

## 3. Reading Java 22 Examples to Identify the Policy to Preserve

A common signature pattern in Java 22 examples is:

```java
// Identifying signature of Java 22 API to migrate.
try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
    // fork tasks requiring all results
    scope.join().throwIfFailed();
    // read successful results
}
```

`ShutdownOnFailure` expresses the requirement: all results are needed; if one task fails, incomplete work is no longer needed. In this API, waiting via `join()` and checking failure via `throwIfFailed()` are two separate operations. The snippet above serves to recognize code needing migration, not as a target template for new programs. [Java 22 Javadoc: ShutdownOnFailure](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html).

Before editing, write down the example's intent:

- Does the parent task need all results or only one successful result?
- Should one error cancel the remaining tasks?
- What deadline governs timeout?
- Which exception types is the caller catching?

Those answers determine how to migrate. Do not merely search-and-replace class names.

## 4. Key Migration Points to the JDK 27 API

| Element in Java 22 Code | Expression on JDK 27 Target |
| --- | --- |
| `new StructuredTaskScope.ShutdownOnFailure()` | `StructuredTaskScope.open()` with default policy requiring all tasks to succeed |
| `scope.join().throwIfFailed()` | `scope.join()`; default policy throws `ExecutionException` if any task fails |
| Subclassing `StructuredTaskScope` to define policy | Design with `StructuredTaskScope.Joiner` per target contract |
| Scope type with one generic parameter | JDK 27 API has `StructuredTaskScope<T, R, R_X>`; local variables typically use `var` |

In JDK 27, `T` describes subtask result type, `R` is the join result type, and `R_X` is the joiner's exception type. `StructuredTaskScope` is an interface opened via factories, so replacing constructors with factories is only part of the migration. [JDK 27 Javadoc: StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

### Do Not Equate Java 22's Base Scope with JDK 27's Default Policy

Java 22's base scope waits for the task group and lets calling code handle results or errors manually. It does not automatically carry `ShutdownOnFailure`'s policy. [Java 22 Javadoc: StructuredTaskScope](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

If old code needs to collect both successes and failures, consider `Joiner.<T>allUntil(task -> false)` on JDK 27 and inspect handles by state. If only one successful result is needed, consider `Joiner.<T>anySuccessfulOrThrow()`. If a list of all succeeded values is needed, `allSuccessfulOrThrow()` returns `List<T>` in fork order. [JDK 27 Javadoc: Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

These are business-driven choices, not identical substitutions across every example.

## 5. Complete Target Example on JDK 27

Suppose an overview screen needs customer name and order count. If either task fails, do not build the overview result. Save as `MigrationDemo.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class MigrationDemo {
    record Dashboard(String customer, int orders) {}

    static String loadCustomer() throws InterruptedException {
        Thread.sleep(60);
        return "Lan";
    }

    static int loadOrders(boolean fail) throws InterruptedException {
        Thread.sleep(120);
        if (fail) {
            throw new IllegalStateException("orders unavailable");
        }
        return 4;
    }

    static Dashboard loadDashboard(boolean fail)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            Subtask<String> customer = scope.fork(MigrationDemo::loadCustomer);
            Subtask<Integer> orders = scope.fork(() -> loadOrders(fail));

            scope.join();

            return new Dashboard(customer.get(), orders.get());
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        boolean fail = args.length > 0 && args[0].equals("fail");
        System.out.println(loadDashboard(fail));
    }
}
```

Methods use `Thread.sleep` to simulate waiting; no external systems are called.

Compared to the Java 22 snippet in section 3, the example updates how the scope opens and moves failure handling into `join()`. Both `get()` calls remain after join. In owner code, `Subtask.get()` does not replace waiting and only reads succeeded outcomes per contract. [JDK 27 Javadoc: Subtask](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

## 6. Running Directly to Verify JDK Configuration

First, check the executables found by the terminal:

```powershell
java --version
javac --version
Get-Command java, javac | Select-Object Name, Source
```

The commands below assume both `java` and `javac` belong to JDK 27. Compile into a dedicated output directory:

```powershell
javac --enable-preview --release 27 -encoding UTF-8 -d out MigrationDemo.java
java --enable-preview --class-path out MigrationDemo
```

Expected output:

```text
Dashboard[customer=Lan, orders=4]
```

Observe the failing branch:

```powershell
java --enable-preview --class-path out MigrationDemo fail
```

This time the program does not print a successful `Dashboard`; the exception from join has the `orders unavailable` error as its cause. Exact stack traces can vary across JDK builds.

You can pass `-Xlint:preview` when compiling to see where preview features are used:

```powershell
javac --enable-preview --release 27 -Xlint:preview -d out MigrationDemo.java
```

`-Xlint:preview` is diagnostic; it does not replace `--enable-preview`. [Oracle: javac options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

When running directly from source, the compiler is invoked by the launcher in the same mode:

```powershell
java --enable-preview --source 27 MigrationDemo.java
```

If packaged as a JAR with an entry point, the flag still belongs to the JVM:

```powershell
java --enable-preview -jar application.jar
```

Launcher options go before the class name, source file name, or `-jar`. Flags placed after the class name or JAR become program arguments and do not enable preview for the JVM. [Oracle: java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 7. Migrating Timeouts and Error Handling to the Target API

Java 22 examples may use `joinUntil(Instant deadline)`. The JDK 27 target configures timeout via `Configuration.withTimeout(Duration)` when opening the scope. If an absolute deadline must be preserved, compute remaining budget close to opening the scope and handle already-expired cases; do not merely rename the method. [Java 22 Javadoc: joinUntil](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html#joinUntil(java.time.Instant)), [JDK 27 Javadoc: Configuration](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html).

Example additional method in `MigrationDemo`, adding `import java.time.Duration`:

```java
static Dashboard loadDashboard(Duration timeout, boolean fail)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            config -> config.withTimeout(timeout))) {
        Subtask<String> customer = scope.fork(MigrationDemo::loadCustomer);
        Subtask<Integer> orders = scope.fork(() -> loadOrders(fail));

        scope.join();
        return new Dashboard(customer.get(), orders.get());
    }
}
```

Under JDK 27's default policy, timeout results in `ExecutionException` with cause `StructuredTaskScope.CancelledByTimeoutException`. Therefore, `catch (TimeoutException)` blocks from Java 22 code must be revisited alongside the wait call. [JDK 27 Javadoc: CancelledByTimeoutException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.CancelledByTimeoutException.html).

Do not use the configured duration as a guarantee on the entire method's maximum duration. `close()` still waits for child threads to finish; tasks must respond to interruption so scope cleanup can complete. [JDK 27 Javadoc: close](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#close()).

## 8. Maven: Configuring Compiler and Test JVM Separately

If placing the example into a Maven project, put the source at `src/main/java/MigrationDemo.java`. The configuration snippet below is for Maven running on **JDK 27**, with no toolchain or test JVM overriding to another JDK. Merge it into the corresponding sections of an existing POM:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The Compiler Plugin provides `enablePreview` and release configuration; this does not configure the test JVM. Surefire passes `argLine` to the forked JVM running tests. If the project already uses `argLine` for agents or coverage, append the flag to the existing setting. [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html), [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html).

Verify the actual JDK with `mvn --version`. If using toolchains, also check the compiler and test JVM selected by the toolchain; do not infer them solely from the JVM running Maven.

`argLine` only takes effect for forked tests. If configured to run tests in-process inside the Maven JVM, the flag must be present when that JVM starts. For integration tests run by another runner, configure that runner accordingly. Test configuration also does not carry over into the JAR launch command in deployment.

## 9. Gradle: Toolchain and Three Task Types

With Gradle, distinguish the JDK running Gradle from the toolchain compiling/running project code. The official compatibility matrix notes Java 27 support starting from Gradle **9.8.0** for toolchains and running Gradle. Check your project's wrapper version. [Gradle: Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html).

Example `build.gradle.kts` for the learning app, with source at `src/main/java/MigrationDemo.java`:

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

application {
    mainClass.set("MigrationDemo")
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
```

`JavaCompile` applies to compilation, `Test` to the test JVM, and `JavaExec` to runs of that task type. Configuring only the compiler is not enough. [Gradle: Enabling Java preview features](https://docs.gradle.org/current/userguide/building_java_projects.html#sec:java_preview_features).

In this example, the `run` task uses `JavaExec` configuration. If distributed via start scripts or an entry point outside Gradle, add the flag to the corresponding launch configuration; a passing `run` task does not prove deployment commands include the flag.

## 10. IDE, CI, and Runtime Environment Must Share the Same Contract

You can use the following table as a configuration checklist for the sample app:

| Component | Value to Confirm |
| --- | --- |
| Reference API | JDK 27 Javadoc |
| Actual compiler | JDK 27 |
| Release level | `27` |
| Compiler options | Includes `--enable-preview` |
| Test JVM | JDK 27, with `--enable-preview` |
| Application JVM | JDK 27, with `--enable-preview` |
| Build tool | Compatible version; toolchain controlled |

In IDEs, project SDK, language level, test configuration, and application VM options are separate settings to check individually. Do not put JVM flags into the program arguments field.

In CI, log which JDK is selected for compiler and tests, then rebuild from source. When changing JDKs, avoid mixing compiled outputs from multiple versions in the same artifact. Runtime environments must be verified via the exact entry point used to launch the app, rather than relying on a successful run inside the IDE.

A classic incident is compiling on a dev machine and passing CI tests, only to fail in a container. When that happens, check the container's JVM and arguments before modifying task logic.

## 11. Diagnosing by Error Category

| Symptom | Where to Check |
| --- | --- |
| `ShutdownOnFailure` not found on target JDK | Code still uses Java 22 API; migrate API per policy |
| Cannot use `join().throwIfFailed()` | Target join contract changed; separate result reading and exception handling for the version |
| Compiler reports preview is not enabled | Check actual compiler command and `enablePreview`/compiler arguments |
| Reports preview is only supported for current release | Match compiler to release; do not enable old previews via a newer compiler |
| Runtime rejects preview class file | Verify JVM receives `--enable-preview` and matches feature version |
| Tests fail while compilation succeeds | Check test JVM separately, especially Surefire or Gradle `Test` |
| JVM does not support class file version | Check which JDK produced bytecode and which JVM is loading it |
| Runs yet results or cancellation changed | Compare policy, outcomes, timeout, and exception causes |

For class files needing investigation, inspect version info with the JDK's `javap` tool:

```powershell
javap -verbose -classpath out MigrationDemo |
    Select-String 'major version|minor version'
```

Preview tagging is a property of class files that depend on preview features, not proof that every class in the same JAR is tagged identically. Use this output to verify class-loading rules, not to patch bytecode to bypass preview requirements.

## 12. Evaluating Migration Results by Behavior

For the `MigrationDemo` example, a migration verification pass should cover the following scenarios:

| Scenario | What to Confirm |
| --- | --- |
| Both tasks succeed | Builds `Dashboard` properly; does not read handles before join |
| Orders task fails | Does not build a success result; preserves failure cause for caller |
| Owner interrupted or scope expires | Stopping behavior and error types match target contract |
| Task is cleaning up resources when cancelled | Scope does not exit before child threads stop |
| Running via deployment entry point | Correct JDK and preview flags, not just working inside the IDE |

If your project environment does not permit preview features, choose an implementation using finalized APIs and design corresponding task management. Simply removing flags does not turn code still referencing preview Structured Concurrency into finalized code.

When a future target release finalizes the feature, check documentation and any other preview usages before removing the flags, and recompile. That decision rests on the actual target API and project artifacts, not solely on the feature name in the Java 22 lesson.
