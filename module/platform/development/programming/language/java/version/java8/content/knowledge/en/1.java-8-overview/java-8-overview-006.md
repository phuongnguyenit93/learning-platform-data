# Practicing on a Supported JDK Using Java 8 Foundations

## 1. Objectives and JDK Selection Principles

This lesson provides hands-on practice with features **introduced in Java 8 that remain widely used in modern Java**: lambda expressions, functional interfaces, the Stream API, `Optional`, `java.time`, and `CompletableFuture`. The goal is to understand and run them on a **vendor-supported JDK** while knowing when backward compatibility with Java 8 must be preserved.

As of November 2026, **Java 25 is the latest LTS release**; Java 21 remains a supported LTS line. You can choose a maintained OpenJDK distribution or an organization-approved JDK. Security update policies, licensing, and support windows vary by vendor; using an LTS release does not replace the responsibility of applying patches.

**Distinctions:**
- *Java 8 origin*: APIs or syntax introduced in Java 8 that remain useful today.
- *Development JDK*: the actual toolkit installed on your machine, e.g., JDK 21/25.
- *Minimum runtime Java version*: the artifact's compatibility contract, decided by the project.
- *Supported runtime*: a specific release still receiving updates, distinct from whether bytecode can theoretically run.

This lesson prioritizes APIs still relevant today. Do not use applets, Java Web Start, internal `sun.*` APIs, or obsolete deployment guides.

### Setup and Verification

Install a **JDK** rather than just a runtime, then open PowerShell, Command Prompt, or a Unix shell:

~~~text
java -version
javac -version
javac --help
~~~

`java` launches the JVM; `javac` compiles Java source; `javac --help` lists the compatibility levels accepted by the current compiler. Do not assume both commands point to the same JDK version: inspect `JAVA_HOME`, `PATH`, IDE JDK settings, build toolchains, and CI if results differ from expectations. Reopen the terminal after changing environment variables.

## 2. Understanding Three Compatibility Layers

| Layer | Meaning | Example |
| --- | --- | --- |
| Source syntax | Which language constructs the compiler understands | Lambda `task -> task.priority` belongs to Java 8 |
| API | Which classes and methods may be called | `LocalDate`, `Collectors.toList()` are from Java 8; `Stream.toList()` is from Java 16 |
| Bytecode/JVM | Minimum JVM version required by `.class` files | Java 8 is major version 52; Java 21 is 65; Java 25 is 69 |

When using a modern JDK and **needing to produce Java 8 API/bytecode-compatible output**, use:

~~~text
javac --release 8 Java8Practice.java
~~~

`--release 8` enforces target Java syntax, allowed APIs, and class file format. It is more reliable than combining `-source 8 -target 8`, because setting only source/target can miss accidental calls to newer APIs. Supported `--release` values depend on the compiler version; check `javac --help`.

This **does not guarantee** that third-party libraries, JVM options, external data, OS behavior, and every execution path are compatible. Supporting a target runtime requires testing both the artifact and its dependencies in the corresponding environment. If a new application deploys exclusively on JDK 21/25, do not downgrade the target to Java 8 merely because you are studying Java 8–era APIs.

## 3. Standalone Integration Practice

Create file **`Java8Practice.java`**. The program processes a task list: filters tasks with priority 5 or higher, sorts by deadline, finds the earliest deadline, computes the day span, and runs an asynchronous computation.

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;

public class Java8Practice {
    private static final class Task {
        final String id;
        final int priority;
        final LocalDate deadline;

        Task(String id, int priority, String deadline) {
            this.id = id;
            this.priority = priority;
            this.deadline = LocalDate.parse(deadline);
        }
    }

    public static void main(String[] args) {
        List<Task> tasks = Arrays.asList(
            new Task("A", 3, "2026-11-10"),
            new Task("C", 8, "2026-11-12"),
            new Task("B", 5, "2026-11-11")
        );

        List<String> selected = tasks.stream()
            .filter(task -> task.priority >= 5)
            .sorted(Comparator.comparing(task -> task.deadline))
            .map(task -> task.id)
            .collect(Collectors.toList());
        System.out.println("Priority: " + String.join(", ", selected));

        Optional<Task> nearest = tasks.stream()
            .min(Comparator.comparing(task -> task.deadline));
        String nearestId = nearest.map(task -> task.id)
            .orElse("none");
        System.out.println("Nearest: " + nearestId);

        long days = ChronoUnit.DAYS.between(
            LocalDate.parse("2026-11-10"),
            LocalDate.parse("2026-11-12"));
        System.out.println("Days: " + days);

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> result =
                CompletableFuture.supplyAsync(
                    () -> tasks.stream()
                        .mapToInt(task -> task.priority).sum(),
                    executor
                ).thenApply(sum -> sum * 2);

            int doubled = result.join();
            System.out.println("Doubled score: " + doubled);

            if (!selected.equals(Arrays.asList("B", "C"))
                    || !"A".equals(nearestId)
                    || days != 2
                    || doubled != 32) {
                throw new AssertionError("Incorrect result");
            }
            System.out.println("Check: PASS");
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run from the directory containing the file on a modern JDK supporting `--release 8`:

~~~text
javac --release 8 -encoding UTF-8 Java8Practice.java
java Java8Practice
~~~

If the program only targets the installed JDK runtime, you can also compile with `javac -encoding UTF-8 Java8Practice.java`. The `-encoding UTF-8` flag ensures the source file is read as UTF-8; be sure to save the file in that encoding. Running `java Java8Practice` assumes `Java8Practice.class` is in the current directory.

**Exact stdout:**

~~~text
Priority: B, C
Nearest: A
Days: 2
Doubled score: 32
Check: PASS
~~~

### Step-by-Step Explanation

**Lambda + Stream:** `filter` keeps B and C (priorities 5 and 8). `sorted(Comparator.comparing(...))` orders by deadline: B (Nov 11) before C (Nov 12); `map` extracts IDs; `collect(Collectors.toList())` builds the result list. Stream intermediate operations are typically lazy; `collect` is the terminal operation. Never reuse a consumed Stream.

**Optional:** `min` returns `Optional<Task>` because the list might be empty. `nearest.map(...).orElse(...)` handles both cases cleanly. Calling `get()` without checking `isPresent()` risks `NoSuchElementException`; use `orElseThrow` only when absence represents a business error.

**java.time:** `LocalDate.parse` reads ISO-8601 dates and creates a zone-less date type. `ChronoUnit.DAYS.between` returns 2 days. When storing global instants, use `Instant`; when handling local time in a region, choose `ZoneId`/`ZonedDateTime`. Avoid converting calendar days by dividing milliseconds by 86,400,000 when time zones or DST apply.

**CompletableFuture:** `supplyAsync` runs the function on the specified executor; `thenApply` applies the transformation once the result arrives; `join()` waits and retrieves the value. Priority sum 3 + 8 + 5 = 16, doubled = 32. `finally` shuts down the executor so the thread pool does not outlive the program.

**Verification:** the `if` checks throw `AssertionError` on mismatch regardless of whether JVM assertions are enabled. In real applications, move such checks into JUnit tests and cover empty inputs, malformed data, and concurrency errors.

## 4. Deterministic Extension Exercises

### 4.1. Count High-Priority Tasks

Add **inside `main`**, right before the block creating `executor`:

~~~java
long highPriorityCount = tasks.stream()
    .filter(task -> task.priority >= 5)
    .count();
System.out.println("High-priority count: " + highPriorityCount);
~~~

The new output line must be `High-priority count: 2`. `count` is a terminal operation; the filter predicate should have no side effects.

### 4.2. Partitioning with a Collector

Add `import java.util.Map;` at the top of the file, then place the following inside `main`:

~~~java
Map<Boolean, Long> counts = tasks.stream()
    .collect(Collectors.partitioningBy(
        task -> task.priority >= 5,
        Collectors.counting()
    ));
System.out.println("Priority group: " + counts.get(true));
~~~

Output: `Priority group: 2`. `partitioningBy` splits strictly into two groups (`true`/`false`); when keys are IDs or categories instead of a boolean condition, consider `groupingBy`. This snippet is an **addition**, not a standalone file.

### 4.3. Empty Input Case

If you replace `tasks` with an appropriately typed empty list, `nearest` becomes `Optional.empty()` and `nearestId` becomes `none`. However, printed lines, counts, and the final check will change accordingly; update the test conditions to match. In business code, use a fallback value only when missing data is a valid state; when existence is mandatory, use `orElseThrow(() -> new IllegalStateException("No tasks"))`.

### 4.4. Asynchronous Error Handling

Inside the `try` block while `executor` is active, you can demonstrate converting an exception into a fallback value:

~~~java
CompletableFuture<Integer> safe = CompletableFuture
    .<Integer>supplyAsync(() -> {
        throw new IllegalStateException("Data source error");
    }, executor)
    .exceptionally(error -> -1);
System.out.println("Fallback value: " + safe.join());
~~~

New line: `Fallback value: -1`. Because the lambda only throws, `<Integer>` supplies the expected type so `exceptionally` receives the right type. This is a **snippet added to the program**, not a standalone program. Without `exceptionally` or `handle`, `join` throws `CompletionException` wrapping the cause. Choose a fallback or rethrow according to business rules; do not mask system failures with arbitrary defaults.

## 5. Setting the Java Target for Real Applications

### Two Scenarios to Keep Separate

**A. New application running on JDK 21/25:** use the toolchain and `release` matching your deployment runtime. Java 8 APIs continue to run on newer JVMs. Do not restrict source compatibility to Java 8 if the product does not require Java 8 support.

**B. Library/application that must remain Java 8–compatible:** compile with `--release 8`, verify dependencies also support Java 8 runtime, check class file versions, and run integration tests on a properly supported target runtime. Do not test on an unpatched legacy JVM in production.

To inspect generated bytecode:

~~~text
javap -verbose Java8Practice
~~~

Look for `major version: 52` when compiled with `--release 8`; for default JDK 21 output, the value is 65, and for default JDK 25 it is 69. This difference indicates the **minimum runtime level**, not that modern code cannot use APIs originating in Java 8.

### Gradle Toolchain Configuration

In `build.gradle` with the Java plugin, using a JDK 25 toolchain and Java 8 target:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 8
}
~~~

This snippet is **Gradle Groovy DSL** configuration, not Java code. If your project uses JDK 21, set toolchain 21. Your Gradle version must support the chosen JDK/toolchain; check Gradle's compatibility matrix. For a new project running on JDK 25, change `options.release = 8` to your intended runtime level such as 25; do not leave it at 8 out of habit.

With modern Maven Compiler Plugin, you can set a property under `<properties>` in `pom.xml`:

~~~xml
<maven.compiler.release>8</maven.compiler.release>
~~~

This is a single configuration element, not a complete POM file. Value `8` is appropriate only when the project has a Java 8 compatibility contract; Maven, the plugin, and the toolchain must be recent enough to support the chosen JDK.

## 6. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | Verification Step |
| --- | --- | --- |
| `javac` not recognized | JDK not installed or `PATH` misconfigured | Check JDK and `PATH`, open a new terminal |
| `java` and `javac` show different versions | Multiple JDKs on the machine | Inspect executable paths, `JAVA_HOME`, IDE/CI config |
| `UnsupportedClassVersionError` | Runtime JVM is older than compiled bytecode | Check runtime and major version, configure `release` properly |
| `cannot find symbol` with `--release 8` | Code calls an API introduced after Java 8 | Pick a compatible API or deliberately raise the target |
| `NoSuchMethodError` at runtime | Runtime library version differs from compile-time version | Inspect dependency tree and runtime artifact |
| Unexpected Stream output | Wrong comparator, data order, or side effects | Test each transformation step with sample data |
| Application fails to exit | Executor not shut down or task is hanging | Shut down pool, apply appropriate timeouts, inspect threads |
| Class-not-found error after upgrading JDK | Depends on components removed from the runtime | Declare maintained dependencies and update configuration |

A program running inside an IDE is not enough to certify production compatibility. Verify clean build commands, dependencies, unit/integration tests, and the CI runtime. Do not disable module encapsulation checks or access internal APIs just to suppress errors during a JDK upgrade.

## 7. Principles for Using Java 8 Knowledge Still Relevant Today

1. **Lambdas are a tool to express behavior**, not a goal to shorten code at all costs. Name variables and write meaningful functions; prioritize readability.
2. **Streams serve clear data transformations.** Do not default to `parallelStream()` hoping for speed: measure performance and consider the common pool, workload size, shared data, and blocking I/O.
3. **`Optional` expresses potentially absent values.** Do not turn all fields and parameters into `Optional`, and never call `get()` unchecked.
4. **`java.time` carries type-specific semantics.** `LocalDate` for dates, `Instant` for instants, `ZonedDateTime` for time-zone logic. Specify time zones at data input/output boundaries.
5. **`CompletableFuture` requires error and resource management.** Define executors, timeout/cancellation policies, and logging; it does not automatically provide retries, transactions, or higher throughput.
6. **Compatibility has three layers.** When using post-Java 8 APIs, document the required Java level; when supporting older runtimes, verify both dependencies and bytecode via builds/tests.
7. **Keep your stack supported.** Apply patches to your JDK, Gradle/Maven, and libraries; avoid obsolete deployment mechanisms and APIs.
8. **Verify with tests.** Cover empty data, malformed input, invalid dates, async errors, and builds on the actual target runtime.

## 8. Self-Assessment Exercises

- Add an `owner` field to `Task` and use `groupingBy` to count tasks per owner. When asserting output, do not rely on `HashMap` iteration order.
- Test with zero tasks and verify `Optional` returns a fallback instead of throwing. Rewrite assertions to match the new state.
- Pass an invalid date string, distinguish a parse error from missing business data, and decide where input validation belongs.
- Modify the async step to simulate a failure; explain when to use `exceptionally`, `handle`, or let the exception propagate.
- Compile the same file once with the default target and once with `--release 8`; use `javap -verbose` to inspect the major version and state the consequence for the runtime JVM.

**You have met the goal** when you can run the program on a maintained JDK, match the sample output, trace data flowing through Stream/`Optional`/`CompletableFuture`, identify which APIs came after Java 8, and pick a build target matching your actual runtime.

## Official Reference Sources

- Java SE Support Roadmap: https://www.oracle.com/java/technologies/java-se-support-roadmap.html
- Java SE Version-Specific Documentation: https://docs.oracle.com/en/java/javase/
- `javac` Compiler and `--release` Option: https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html
- JDK Migration Guide: https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html

Consult the documentation for the **exact JDK version and distribution you use** before adopting new APIs, upgrading toolchains, or changing deployment targets.