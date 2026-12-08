# Measuring the Impact of Test Forks, Compiler, I/O, and Dependency Resolution in Gradle

## 1. The Problem to Solve

A Java build can be slow due to compilation, launching test JVMs, reading and writing thousands of files, or querying Maven repositories. Looking only at total build duration and blindly raising worker counts, bumping heap, or deleting caches makes it very easy to optimize the wrong cause.

This lesson belongs to the **Build Performance** group under **Build Tool Gradle**, focusing on **“Measuring the impact of test forks, compiler, I/O, and dependency resolution”**.

Objectives:

1. Measure **wall-clock build time**, **task duration**, configuration time, dependency resolution, and the critical path.
2. Understand **Test.maxParallelForks** and **Test.forkEvery**, and distinguish them from **--parallel**, **--max-workers**, and JUnit parallelism.
3. Compare **JavaCompile.options.fork**, incremental compilation, compile avoidance, and toolchain impact.
4. Separate **filesystem I/O** time from CPU and network, especially for Copy/Sync, JARs, and reports.
5. Distinguish **dependency graph resolution**, repository metadata lookups, artifact downloads, and the dependency cache.
6. Design warm/cold benchmarks with warm-ups, repetitions, and median measurements instead of drawing conclusions from a single run.
7. Use **--profile**, **--info**, Build Scan/Develocity, logs, and a Java 17 program outputting CSV results.
8. Practice with Gradle Groovy DSL, Java 17, JUnit 5, a multi-project build, and repeatable experiments.
9. Detect side effects: increased CPU contention, GC, flakiness, RAM exhaustion, slow Maven proxies, and distorted measurements due to `UP-TO-DATE`/`FROM-CACHE`.
10. Make optimization decisions suited for desktops and CI without sacrificing correctness or security.

**Principle:** Establish *what is being measured*, *which conditions are held fixed*, and *what evidence proves the cause* before altering Gradle configuration.

## 2. Different Categories of Time

~~~text
Gradle invocation
  |
  +-- JVM launcher / Daemon startup
  |
  +-- Initialization and settings
  |
  +-- Project configuration
  |     +-- Plugin resolution / configuration cache
  |     +-- Possible unwanted dependency resolution
  |
  +-- Task graph
  |
  +-- Tasks on the critical path
         +-- compileJava              CPU, compiler, source/classpath I/O
         +-- compileTestJava          CPU, test classpath
         +-- test                     forked JVMs, test bodies, GC, reports
         +-- processResources/Sync    filesystem metadata + bytes
         +-- publish/artifact tasks   packaging, network (if selected)
  |
  v
BUILD COMPLETE
~~~

**Wall-clock duration** measures from when Gradle is invoked until the process exits. **Task duration** measures an individual task. **CPU time** measures actual CPU execution time. A task's **elapsed wall time** can be large while it waits on I/O, process startup, locks, network, or JVM GC.

Tasks can overlap under parallel execution. Never sum all task durations and treat that total as the overall build duration.

| Metric | Question it answers | Limitation |
| --- | --- | --- |
| Total wall time | How long did the user wait? | Bundles launcher, configuration, tasks, and reporting |
| Configuration time | Did time go into setup before tasks ran? | Does not isolate compiler/test performance |
| Task duration | Which task took the longest? | Does not separate CPU from I/O without auxiliary metrics |
| Critical path | Which work blocks build completion? | Not every slow task lies on the critical path |
| CPU utilization/GC | Is the JVM CPU-bound or under memory pressure? | Can hide contention on shared hosts |
| Disk throughput/IOPS/latency | Is the build waiting on the filesystem? | Filesystem cache can skew cold-I/O conclusions |
| Network requests/downloads | Is the Maven repo/remote cache slow? | Not all dependency resolution involves downloads |
| Test count/JUnit reports | Did all intended tests actually run? | Not directly a performance metric |
| Task outcome | `EXECUTED`, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`? | Does not replace benchmark timing |

## 3. Official Measurement Tools

### 3.1. Gradle profile

~~~bash
./gradlew :app:test --profile --console=plain
~~~

**--profile** writes an HTML report under the build's **build/reports/profile/** directory. It breaks down time across build phases and task execution. This is a timing overview; it is **not a CPU sampling profiler** and will not automatically tell you how long each test process spent in GC.

### 3.2. Gradle info logs

~~~bash
./gradlew :app:compileJava --info --console=plain
~~~

**--info** helps reveal why a task re-ran, reasons for up-to-date/cache misses, certain dependency resolution/download events, and compiler-related messages.

**Never compare A/B samples using different logging levels.** Excessive logging adds I/O and console overhead, especially across thousands of test cases.

### 3.3. Build Scan

~~~bash
./gradlew :app:test --scan
~~~

Build Scan/Develocity provides task timelines, performance insights, network activity, dependency resolution breakdowns, test class durations, and caching data. Enabling scans may require plugins/terms/servers and publishes build data. Only use it if organizational policy permits; for projects with secrets or internal paths, review diagnostic-sharing policies first.

### 3.4. OS/JVM tools

Use appropriate OS tools to watch CPU %, vCPU quota, RSS/heap, garbage collection, disk read/write, file-open latency, and network activity. Linux offers `top`, `pidstat`, and `iostat` when installed; macOS has Activity Monitor; Windows has Task Manager, Resource Monitor, and Performance Monitor. For deep Java CPU/memory profiling, use JFR, but keep in mind profilers add overhead: run them in a separate diagnostic pass rather than mixing them into benchmark samples.

## 4. Designing Controlled Measurements

**Never guess from a single run.** Procedure:

1. Record commit hash, Gradle Wrapper version, Gradle runtime JVM, Java toolchain, CPU/vCPU count, RAM, disk type, and CI image.
2. Identify one primary variable: `testForks`, `forkEvery`, `compilerFork`, file count/size, or dependency cache state.
3. Choose an appropriate workload and ensure it actually performs work.
4. Run warm-ups to download dependencies, compile Java sources, and warm the Gradle Daemon.
5. Measure at least several iterations; with high variance, run 5–10 or more.
6. Hold cache policy, test counts, and source inputs constant.
7. Alternate order (`A/B/B/A`) to mitigate thermal throttling or noisy-neighbor bias.
8. Save logs/CSV, compute median and spread.
9. Inspect the task timeline to verify whether the change shortened the critical path.
10. Verify tests pass, artifacts are intact, and flakiness/OOMs did not rise.
11. Keep a change only when the benefit is consistent and reproducible.
12. Roll back if the improvement falls within noise.

Example numbers (**hypothetical for illustration**, not actual benchmark measurements):

| Variant | Run 1 | Run 2 | Run 3 | Median |
| --- | ---: | ---: | ---: | ---: |
| A | 5.10 s | 4.95 s | 7.20 s | 5.10 s |
| B | 4.70 s | 4.80 s | 6.95 s | 4.80 s |

Median B is lower than A, yet small differences can be drowned out by noise. Never cherry-pick the single fastest run.

## 5. Test Forks: Three Distinct Levels of Parallelism

In Gradle:

- **--parallel** enables scheduling tasks from multiple projects concurrently when the task graph and compatibility allow.
- **--max-workers=N** limits Gradle's worker budget for parallel work.
- **Test.maxParallelForks=N** sets the maximum concurrent **JVM test workers** for a single `Test` task.
- **JUnit Jupiter parallel execution** parallelizes tests inside one JVM: this is a different layer, not `Test.maxParallelForks`.

Example:

~~~text
--parallel            : task execution across projects
--max-workers=4       : Gradle worker budget cap
maxParallelForks = 2  : up to two concurrent JVM test workers for a Test task
JUnit parallel mode   : multiple test threads inside a JVM (if enabled separately)
~~~

Worker resource limits, test class count, CPU/RAM, and concurrent tasks govern actual concurrency. Never claim `maxParallelForks=4` means four JVMs are active at every moment.

### 5.1. maxParallelForks

Per Gradle docs, the default is **maxParallelForks=1**. Increasing it to 2, 4, or another suitable number can speed up a test suite when test classes are independent and sufficient CPU is available.

Risks:

- CPU-bound tests contend for cores, increasing latency.
- JVM startup, metaspace, thread stacks, and heaps consume additional RAM.
- Shared databases, hardcoded TCP ports, temp directories, or out-of-process static state cause races/flakiness.
- I/O and report generation contend for bandwidth.
- CI container vCPU quotas can be lower than reported host CPUs.
- One very slow test class can make a single worker the critical path.

### 5.2. forkEvery

Per Gradle docs:

- **forkEvery=0** (default): no limit on how many test classes a test worker JVM runs before replacement.
- **forkEvery=1**: each test class runs in a fresh worker JVM, incurring high startup cost.
- **forkEvery=100**: worker JVMs are replaced after at most roughly 100 test classes.

`forkEvery` controls **process replacement frequency**, not **concurrent** process count. Do not set `forkEvery=1` thinking it is needed to “enable JVM forking”: Gradle `Test` tasks already run tests in separate processes from the Gradle build process.

| maxParallelForks | forkEvery | Meaning |
| ---: | ---: | --- |
| 1 | 0 | One worker, reused across the suite |
| 2 | 0 | Up to two workers, each reused |
| 4 | 0 | More workers, potential contention increase |
| 1 | 1 | Frequent JVM startup per test class |
| 2 | 1 | Parallel + continuous worker replacement |
| 2 | 100 | Parallel, periodic replacement to contain leaks |

A low `forkEvery` can work around memory/static-state leaks in legacy frameworks, though fixing the root cause is preferable and `forkEvery` should only be lowered with evidence.

## 6. Compiler Forking Differs from Test Forking

**JavaCompile.options.fork** runs the Java compiler in a separate process rather than Gradle's default in-process compiler execution path. A separate compiler process can ease pressure on the Gradle JVM and improve GC behavior in large builds. Gradle can reuse forked compiler processes within the same build.

Groovy DSL:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.fork = true
}
~~~

Measure both **false** and **true**. With few Java files, a forked compiler may add startup/memory overhead with no gain. With many source files or parallel compilation on a machine with ample RAM, results can differ.

**Do not confuse compiler forks with JVM Test forks**: `compilerFork` controls the compiler process; `maxParallelForks` controls test worker processes.

### 6.1. Incremental compilation and compile avoidance

- **Incremental compilation**: `JavaCompile` runs, recompiling only the necessary subset of sources based on changes.
- **Compile avoidance**: a downstream project can skip running `JavaCompile` when a dependency changes its implementation without changing its public ABI.
- **UP-TO-DATE**: the task does not need to run because current inputs/outputs remain valid.
- **FROM-CACHE**: the task skips its action by restoring outputs from the cache.

When testing compiler forking, pass **--rerun-tasks --no-build-cache** to force real compilation. When testing incremental compilation/compile avoidance, **do not pass --rerun-tasks**, since that flag prevents Gradle from avoiding work.

## 7. Well-Structured Java 17 Lab

Create **gradle-performance-lab** containing:

~~~text
gradle-performance-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── library/
│   ├── build.gradle
│   └── src/main/java/demo/library/GreetingFormatter.java
├── app/
│   ├── build.gradle
│   ├── src/main/java/demo/app/Main.java
│   └── src/test/java/demo/app/
│       ├── AlphaTest.java
│       ├── BetaTest.java
│       ├── GammaTest.java
│       └── DeltaTest.java
└── tools/src/demo/tools/
    ├── Fixtures.java
    └── Measure.java
~~~

In this lab:

- **:library** provides a Java class consumed by `app`.
- **:app** is a Java application with four independent test classes.
- **copyIo** measures a `Sync` task using generated binary fixtures.
- **resolveTestArtifacts** requires actual JUnit dependency files, letting us observe resolution and downloads.
- **Fixtures.java** generates a fixed file count and byte size.
- **Measure.java** invokes Gradle multiple times and logs timing to CSV.

Requirements: **JDK 17**, a compatible Gradle Wrapper, and Maven Central/mirror for JUnit. If no Wrapper exists yet, run **gradle wrapper** once with an installed Gradle CLI, then commit the Wrapper scripts, JAR, and properties. Never use a Wrapper JAR of unknown provenance.

## 8. settings.gradle

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'gradle-performance-lab'
include 'library', 'app'
~~~

Use **include** because `library` and `app` are subprojects of the same build. **mavenCentral()** is only needed for JUnit dependencies; `library` does not need to be published to Maven Local since `app` uses a project dependency.

## 9. Root build.gradle

~~~groovy
plugins {
    id 'base'
}

tasks.register('copyIo', Sync) {
    from(layout.projectDirectory.dir('io-fixtures'))
    into(layout.buildDirectory.dir('io-copy'))
}
~~~

The root **base** plugin provides **clean**. `copyIo` reads **io-fixtures/** (created later) and syncs it into **build/io-copy/**.

Do not blindly label `Sync`'s duration “disk throughput”: it includes Gradle startup/configuration, task snapshots, metadata operations, byte transfers, and OS page cache effects.

## 10. library/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)

    options.fork = providers.gradleProperty('compilerFork')
            .map { it.toBoolean() }
            .getOrElse(false)

    options.incremental = providers.gradleProperty('incrementalCompiler')
            .map { it.toBoolean() }
            .getOrElse(true)
}
~~~

Knobs:

- **-PcompilerFork=true/false** toggles the compiler process policy.
- **-PincrementalCompiler=true/false** controls incremental compilation.
- **Java toolchain 17** and **--release 17** preserve compiler target and Java API compatibility.
- **UTF-8** avoids output differences caused by default charsets.

When measuring `compilerFork`, hold `incrementalCompiler` constant. When measuring compile avoidance, do not pass `--rerun-tasks`.

## 11. library/src/main/java/demo/library/GreetingFormatter.java

~~~java
package demo.library;

public final class GreetingFormatter {
    private GreetingFormatter() {
    }

    public static String message(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }
        return "Hello, " + name.trim() + "!";
    }
}
~~~

The public method **message(String)** has a stable ABI. To test an implementation-only change, swap **name.trim()** for **name.strip()** without altering the method signature. For ASCII input **" Gradle "**, both return **Hello, Gradle!**.

## 12. app/build.gradle

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':library')

    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)

    options.fork = providers.gradleProperty('compilerFork')
            .map { it.toBoolean() }
            .getOrElse(false)

    options.incremental = providers.gradleProperty('incrementalCompiler')
            .map { it.toBoolean() }
            .getOrElse(true)
}

tasks.named('test', Test) {
    useJUnitPlatform()

    maxParallelForks = providers.gradleProperty('testForks')
            .map { Integer.parseInt(it) }
            .getOrElse(1)

    forkEvery = providers.gradleProperty('forkEvery')
            .map { Long.parseLong(it) }
            .getOrElse(0L)

    maxHeapSize = '256m'

    testLogging {
        showStandardStreams =
                providers.gradleProperty('showTestWorkers')
                        .map { it.toBoolean() }
                        .getOrElse(false)
    }

    if (providers.gradleProperty('benchTests')
            .map { it.toBoolean() }.getOrElse(false)) {
        // Rerun only the test task during benchmarking, without forcing compilation.
        outputs.upToDateWhen { false }
    }
}

tasks.register('resolveTestArtifacts', Sync) {
    from(configurations.testRuntimeClasspath)
    into(layout.buildDirectory.dir('dependency-probe'))
}
~~~

**Why is this configuration helpful?**

- `testForks` controls the number of Gradle Test worker JVMs.
- `forkEvery` controls max test classes before replacing a JVM.
- `maxHeapSize` is the heap **per Test worker**, not total CI memory. JVMs also use metaspace, threads, native memory, plus the Gradle Daemon.
- `showTestWorkers` enables standard streams only for diagnostics, keeping it off during benchmarks to avoid logging overhead.
- **benchTests=true** prevents `:app:test` from being `UP-TO-DATE`; pair with **--no-build-cache** to prevent `FROM-CACHE` and force the `Test` action to execute on every sample. Upstream compiler tasks can stay `UP-TO-DATE`.
- **resolveTestArtifacts** copies JARs from `testRuntimeClasspath` into `app/build/dependency-probe`; its duration equals **resolution + downloads if needed + file copy**, so never treat the entire time as network latency.

Caution: repeatedly benchmarking **:app:test** on a tiny JUnit suite can be dominated by Gradle configuration and JVM startup. Always inspect task durations separately.

## 13. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.library.GreetingFormatter;

public final class Main {
    private Main() {
    }

    public static String message() {
        return "RESULT=" +
                GreetingFormatter.message(" Gradle ");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Run:

~~~bash
./gradlew :app:run --console=plain
~~~

**Exact stdout of the Java program:**

~~~text
RESULT=Hello, Gradle!
~~~

Gradle also prints task statuses, daemon messages, and warnings; this block shows only `Main`'s output.

## 14. Four JUnit Jupiter Test Classes

Each class has a test method sleeping for 300 ms to simulate work that can overlap across multiple JVMs. This is solely a **synthetic wait-bound workload**, not representative of CPU-bound production tests.

### AlphaTest.java

Create **app/src/test/java/demo/app/AlphaTest.java**:

~~~java
package demo.app;

import demo.library.GreetingFormatter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AlphaTest {
    @Test
    void checksAlpha() throws InterruptedException {
        Thread.sleep(300);
        assertEquals(
                "Hello, Alpha!",
                GreetingFormatter.message(" Alpha "));
        System.out.println(
                "TEST_WORKER=" +
                System.getProperty("org.gradle.test.worker"));
    }
}
~~~

### BetaTest.java

Create **app/src/test/java/demo/app/BetaTest.java**:

~~~java
package demo.app;

import demo.library.GreetingFormatter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class BetaTest {
    @Test
    void checksBeta() throws InterruptedException {
        Thread.sleep(300);
        assertEquals(
                "Hello, Beta!",
                GreetingFormatter.message(" Beta "));
        System.out.println(
                "TEST_WORKER=" +
                System.getProperty("org.gradle.test.worker"));
    }
}
~~~

### GammaTest.java

Create **app/src/test/java/demo/app/GammaTest.java**:

~~~java
package demo.app;

import demo.library.GreetingFormatter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GammaTest {
    @Test
    void checksGamma() throws InterruptedException {
        Thread.sleep(300);
        assertEquals(
                "Hello, Gamma!",
                GreetingFormatter.message(" Gamma "));
        System.out.println(
                "TEST_WORKER=" +
                System.getProperty("org.gradle.test.worker"));
    }
}
~~~

### DeltaTest.java

Create **app/src/test/java/demo/app/DeltaTest.java**:

~~~java
package demo.app;

import demo.library.GreetingFormatter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DeltaTest {
    @Test
    void checksDelta() throws InterruptedException {
        Thread.sleep(300);
        assertEquals(
                "Hello, Delta!",
                GreetingFormatter.message(" Delta "));
        System.out.println(
                "TEST_WORKER=" +
                System.getProperty("org.gradle.test.worker"));
    }
}
~~~

The four tests are independent and neither write shared files nor bind ports. The property **org.gradle.test.worker** gives the worker process identifier per Gradle docs; exact values depend on the run, so do not expect a fixed worker ID in stdout.

Check:

~~~bash
./gradlew :app:test \
  -PtestForks=2 -PforkEvery=0 \
  -PbenchTests=true -PshowTestWorkers=true \
  --no-build-cache --console=plain
~~~

When benchmarking, **omit `-PshowTestWorkers=true`** because console output adds overhead.

## 15. Generating Binary Files to Measure I/O

Create **tools/src/demo/tools/Fixtures.java**:

~~~java
package demo.tools;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

public final class Fixtures {
    private Fixtures() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: Fixtures <directory> <count> <kib>");
        }

        Path directory = Path.of(args[0]);
        int count = Integer.parseInt(args[1]);
        int kib = Integer.parseInt(args[2]);

        if (count < 1 || count > 1000 ||
                kib < 1 || kib > 2048) {
            throw new IllegalArgumentException(
                "count 1..1000 and KiB 1..2048 required");
        }

        Files.createDirectories(directory);

        byte[] bytes = new byte[kib * 1024];
        long total = 0L;

        for (int file = 0; file < count; file++) {
            for (int i = 0; i < bytes.length; i++) {
                bytes[i] = (byte) ((file * 31 + i) & 255);
            }

            String name = String.format(
                    Locale.ROOT, "data-%04d.bin", file);

            Files.write(directory.resolve(name), bytes);
            total += bytes.length;
        }

        System.out.println(
                "FILES=" + count + ";BYTES=" + total);
    }
}
~~~

Linux/macOS commands:

~~~bash
mkdir -p tools/out
javac --release 17 -encoding UTF-8 \
  -d tools/out tools/src/demo/tools/Fixtures.java

java -cp tools/out demo.tools.Fixtures \
  io-fixtures 64 64
~~~

**Exact stdout:**

~~~text
FILES=64;BYTES=4194304
~~~

64 files × 64 KiB = 4 MiB.

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force tools\out | Out-Null
javac --release 17 -encoding UTF-8 -d tools\out tools\src\demo\tools\Fixtures.java
java -cp tools\out demo.tools.Fixtures io-fixtures 64 64
~~~

To measure real throughput, generate a larger dataset, e.g., **64 × 1024 KiB** for 64 MiB. Ensure sufficient disk space/quota and write only inside the lab's **io-fixtures** directory.

**Important:** when changing from 512 files down to 64 files in the same folder, old files may remain. Use a new directory per workload or intentionally clean the fixture directory so comparisons are not skewed.

## 16. Java 17 Benchmark Runner Writing CSV

Create **tools/src/demo/tools/Measure.java**:

~~~java
package demo.tools;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public final class Measure {
    private Measure() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 4) {
            throw new IllegalArgumentException(
                "Usage: Measure <label> <runs> <command> [args...]");
        }

        String label = args[0];
        int runs = Integer.parseInt(args[1]);

        if (!label.matches("[A-Za-z0-9_-]+") || runs < 1) {
            throw new IllegalArgumentException(
                "A safe label and positive runs are required");
        }

        List<String> command =
                Arrays.asList(args).subList(2, args.length);

        Path root = Path.of("bench-results");
        Path logs = root.resolve("logs");
        Path csv = root.resolve("samples.csv");

        Files.createDirectories(logs);

        if (Files.notExists(csv)) {
            Files.writeString(csv,
                    "scenario,iteration,wall_ms,exit_code\n",
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW);
        }

        for (int iteration = 1;
                iteration <= runs;
                iteration++) {
            Path log = logs.resolve(
                    label + "-" + iteration + ".log");

            ProcessBuilder builder =
                    new ProcessBuilder(command);
            builder.redirectErrorStream(true);
            builder.redirectOutput(log.toFile());

            long started = System.nanoTime();
            int exitCode = builder.start().waitFor();
            long elapsed = System.nanoTime() - started;

            String sample = String.format(
                    Locale.ROOT,
                    "%s,%d,%.3f,%d%n",
                    label, iteration,
                    elapsed / 1_000_000.0,
                    exitCode);

            Files.writeString(csv, sample,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.APPEND);

            System.out.print(sample);

            if (exitCode != 0) {
                throw new IllegalStateException(
                    "Command failed; read log " + log);
            }
        }
    }
}
~~~

Significance:

- **System.nanoTime()** measures elapsed time on a monotonic clock, safer than wall-clock timestamps that can jump due to NTP.
- Writes **bench-results/samples.csv** plus a separate log per iteration.
- **wall_ms** covers launcher, configuration, compilation/testing, and reporting: it is not the duration of a single task.
- A non-zero exit code halts the benchmark, preventing failed builds from counting as performance wins.
- Does not clear caches or run warm-ups automatically; the operator controls workload and cache policy.
- Re-running with the same label overwrites previous iteration logs; use a distinct label per batch to preserve history.

Compile:

~~~bash
javac --release 17 -encoding UTF-8 \
  -d tools/out tools/src/demo/tools/Measure.java
~~~

Windows:

~~~powershell
javac --release 17 -encoding UTF-8 -d tools\out tools\src\demo\tools\Measure.java
~~~

Example measurement:

~~~bash
java -cp tools/out demo.tools.Measure \
  smoke 1 ./gradlew :app:run --console=plain
~~~

The CSV records the actual measured `wall_ms`, so `Measure` has no fixed stdout timing number.

## 17. Baseline and Warm-Up

Run from the project root:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :library:compileJava
./gradlew :app:compileJava
./gradlew :app:test
./gradlew :app:run
~~~

Java Main stdout:

~~~text
RESULT=Hello, Gradle!
~~~

Run warm-up:

~~~bash
./gradlew :app:test \
  -PtestForks=1 -PforkEvery=0 \
  -PbenchTests=true \
  --no-build-cache --console=plain
~~~

This warm-up downloads dependencies, compiles sources, and warms up the Daemon. During subsequent benchmarks, check that **:library:compileJava** and **:app:compileJava** stay `UP-TO-DATE`, while **:app:test** is `EXECUTED` due to `benchTests=true`.

If `Test` reports **NO-SOURCE**, test count differs from 4, a test fails, or `JavaCompile` runs because sources changed, the sample is invalid for evaluating test-fork performance.

## 18. Measuring maxParallelForks=1, 2, 4

Run three variants on the same runner:

~~~bash
java -cp tools/out demo.tools.Measure \
  forks1 3 ./gradlew :app:test \
  -PtestForks=1 -PforkEvery=0 -PbenchTests=true \
  --no-build-cache --max-workers=4 --console=plain

java -cp tools/out demo.tools.Measure \
  forks2 3 ./gradlew :app:test \
  -PtestForks=2 -PforkEvery=0 -PbenchTests=true \
  --no-build-cache --max-workers=4 --console=plain

java -cp tools/out demo.tools.Measure \
  forks4 3 ./gradlew :app:test \
  -PtestForks=4 -PforkEvery=0 -PbenchTests=true \
  --no-build-cache --max-workers=4 --console=plain
~~~

Windows PowerShell example:

~~~powershell
java -cp tools\out demo.tools.Measure forks1 3 cmd.exe /c gradlew.bat :app:test -PtestForks=1 -PforkEvery=0 -PbenchTests=true --no-build-cache --max-workers=4 --console=plain
~~~

**This is only an initial batch.** Reverse the variant order in the next batch (4, 2, 1) using fresh labels. If the CPU quota is only 2 vCPUs or RAM is low, do not force 4 forks and blame Gradle for an OOM.

### 18.1. How to read the results

- **bench-results/samples.csv**: total elapsed wall time per iteration.
- **bench-results/logs/**: task outcomes and console diagnostics.
- **--profile** or Build Scan: actual `Test` task duration and critical path.
- **JUnit XML**: verify all 4 methods ran with no unexpected skips/failures.
- **OS metrics**: CPU utilization, peak memory/RSS, I/O, and GC.

Do not assume **forks4 is automatically fastest** just because four tests sleep 300 ms. JVM startup and JUnit initialization overhead can outweigh the overlapped sleep time.

## 19. Measuring forkEvery=0 vs. forkEvery=1

Hold `testForks=1` and vary only JVM replacement frequency:

~~~bash
java -cp tools/out demo.tools.Measure \
  reuseJvm 3 ./gradlew :app:test \
  -PtestForks=1 -PforkEvery=0 -PbenchTests=true \
  --no-build-cache --max-workers=4 --console=plain

java -cp tools/out demo.tools.Measure \
  newJvmPerClass 3 ./gradlew :app:test \
  -PtestForks=1 -PforkEvery=1 -PbenchTests=true \
  --no-build-cache --max-workers=4 --console=plain
~~~

**forkEvery=1** normally increases startup overhead, though its isolation benefit can matter for tests suffering memory leaks or static-state contamination. Try 100 or another tuned value when suites contain thousands of classes.

With only a single test class, comparing forks 1 vs. 4 shows little difference because there are not enough classes to distribute across workers. The lab uses four classes to make the effect observable.

## 20. Measuring Compiler Fork

In both **library** and **app**, the Gradle property **compilerFork** controls `options.fork`:

~~~bash
java -cp tools/out demo.tools.Measure \
  compilerDefault 3 ./gradlew :app:compileJava \
  -PcompilerFork=false \
  --rerun-tasks --no-build-cache \
  --max-workers=2 --console=plain

java -cp tools/out demo.tools.Measure \
  compilerForked 3 ./gradlew :app:compileJava \
  -PcompilerFork=true \
  --rerun-tasks --no-build-cache \
  --max-workers=2 --console=plain
~~~

Why **--rerun-tasks --no-build-cache**? If `compileJava` ends up `UP-TO-DATE` or `FROM-CACHE`, you are measuring task avoidance or cache restore, not the compiler process.

The command measures `:app`'s **compiler chain**, including its producer `:library`. With only two Java files, the difference is mostly startup/overhead and may be negligible; large production projects reveal much clearer differences.

Combine with `--profile`:

~~~bash
./gradlew :app:compileJava \
  -PcompilerFork=true \
  --rerun-tasks --no-build-cache \
  --profile --console=plain
~~~

**Never claim `compilerFork=true` is always faster.** For small compile workloads, process startup and memory overhead can slow it down. On large builds, monitor compiler daemons/processes, Gradle GC, and CPU usage.

## 21. Measuring Incremental Compilation and Compile Avoidance

### 21.1. Changing implementation while preserving ABI

In `library`, replace:

~~~java
return "Hello, " + name.trim() + "!";
~~~

with:

~~~java
return "Hello, " + name.strip() + "!";
~~~

Keep the signature of **message(String)** identical. Run:

~~~bash
./gradlew :app:compileJava \
  --no-build-cache --info --console=plain
~~~

**Expected outcome under normal conditions:**

~~~text
> Task :library:compileJava
> Task :app:compileJava UP-TO-DATE
~~~

Because `library`'s Java source changed, `library` compiles, yet since the public ABI did not change, `app` benefits from compile avoidance. This is highly valuable in large projects.

**Do not pass `--rerun-tasks`** in this experiment, as it forces `:app:compileJava` to execute and hides compile avoidance.

### 21.2. Changing the public API

Changing a method signature or public type dependency alters the ABI and forces downstream projects to recompile. Run compilation and inspect `--info` and task outputs. Afterward, restore the lab source. Never use an ABI change to benchmark an implementation-only case.

### 21.3. api and implementation

With **java-library**, use **api** for dependencies exposed in the public API and **implementation** for internal-only dependencies. This trims downstream compile classpaths and improves compile avoidance. Do not put every dependency into `api` for “simplicity”, as it causes unnecessary downstream recompilations.

### 21.4. Annotation processors

Annotation processors add compiler initialization, scanning, and file generation time. Declare processors on **annotationProcessor** / **testAnnotationProcessor**, and check incremental annotation processing support, generated source outputs, and classpaths. Compiler forking alone does not solve annotation processor bottlenecks.

## 22. I/O: Files, Bytes, and Filesystem Latency

A Gradle build reads many source/JAR files, scans metadata, and writes class files, JUnit reports, JAR ZIP entries, copied resources, and cached outputs.

Two workloads totaling 4 MiB can behave very differently:

| Workload | Files | KiB/file | Total |
| --- | ---: | ---: | ---: |
| A | 64 | 64 | 4 MiB |
| B | 512 | 8 | 4 MiB |
| C | 64 | 1024 | 64 MiB |
| D | 128 | 1024 | 128 MiB |

B incurs far more file opens and metadata entries; C stresses raw byte throughput. OS filesystem caches, antivirus software, NFS/overlayfs, drive hardware, and concurrent CI tasks all influence results.

### 22.1. Running copyIo

After generating data with `Fixtures`:

~~~bash
./gradlew copyIo --no-build-cache --console=plain
./gradlew copyIo --no-build-cache --console=plain
~~~

The second run will be `UP-TO-DATE`, so it **does not measure copy throughput**.

To force the task to execute:

~~~bash
./gradlew copyIo \
  --rerun-tasks --no-build-cache \
  --profile --console=plain
~~~

However, when the destination already holds all files, `Sync` can leverage per-file checks or OS cache. That measures steady-state task overhead, not a fresh physical disk copy.

### 22.2. Controlled fresh destination

Linux/macOS from the **lab root**:

~~~bash
rm -rf build/io-copy
./gradlew copyIo --no-build-cache --profile --console=plain
~~~

Windows PowerShell:

~~~powershell
Remove-Item -LiteralPath build\io-copy -Recurse -Force -ErrorAction SilentlyContinue
.\gradlew.bat copyIo --no-build-cache --profile --console=plain
~~~

Delete only the lab's **build/io-copy**; never delete a production workspace or `~/.gradle`. Run several iterations, clearing the destination before each run and recording durations. The **OS page cache** may still hold source bytes in RAM; distinguish “fresh destination” from “cold disk cache”.

### 22.3. Generating a larger workload

~~~bash
java -cp tools/out demo.tools.Fixtures \
  io-fixtures 64 1024
~~~

Stdout:

~~~text
FILES=64;BYTES=67108864
~~~

If the fixtures directory still contains files from an earlier run with a higher count, use a separate directory or explicitly clean the lab fixture directory before comparing. Do not commit generated I/O fixtures to Git.

### 22.4. Reporting and packaging I/O

`Test` tasks write JUnit XML/HTML; JaCoCo, Checkstyle, and Javadoc plugins emit many output files. If reporting is expensive, measure it separately. Never disable JUnit XML in CI if your organization relies on it to track flaky tests; only adjust report formats when downstream consumers are known and savings are proven.

When JAR/ZIP tasks are slow, inspect entry count, compression, reproducibility, archive signing, antivirus, and disk latency. Do not lump all ZIP packaging into “slow compiler”.

## 23. Dependency Resolution Differs from Downloading JARs

Gradle can spend time on:

1. Resolving requested versions and variants.
2. Reading POM / Gradle Module Metadata.
3. Resolving transitive dependencies, constraints, and platforms.
4. Identifying the origin repository for each module.
5. Checking metadata freshness for dynamic/changing versions.
6. Downloading artifact files if not yet cached.
7. Snapshotting inputs and supplying classpaths to `JavaCompile`/`Test`.

**Dependency resolution does not always involve downloading JARs.** Tasks like `dependencies` may only resolve graphs/metadata. The lab's `resolveTestArtifacts` task forces Gradle to supply actual JAR files, though it also incurs copy I/O.

### 23.1. Inspecting the dependency graph

~~~bash
./gradlew :app:dependencies \
  --configuration testRuntimeClasspath \
  --profile --console=plain
~~~

This prints a metadata/graph report. It does not prove all JAR bytes were downloaded during the current invocation.

### 23.2. Forcing artifact files to be materialized

~~~bash
./gradlew :app:resolveTestArtifacts \
  --no-build-cache --info --profile --console=plain
~~~

The `Sync` task reads `testRuntimeClasspath` and copies the JARs into **app/build/dependency-probe**.

**Proper interpretation:** total task time = dependency resolution (if needed) + artifact download (if missing) + snapshotting + file copy. To isolate network time, check the Build Scan Network Activity / Dependency Resolution tabs if permitted, or read `--info`/network logs.

### 23.3. Warm dependency cache

Running the task twice may hit `UP-TO-DATE` on the second run because the copied outputs are still valid. Never call that “fast dependency cache”. To observe warmed artifact resolution, delete only **app/build/dependency-probe** in the lab and re-run while preserving the Gradle User Home cache.

### 23.4. Safe cold dependency cache

Do not wipe **~/.gradle/caches/** on a user machine, as that affects all projects. Use a **dedicated `GRADLE_USER_HOME` for benchmarking**:

~~~bash
mkdir -p bench-gradle-home

GRADLE_USER_HOME="$PWD/bench-gradle-home" \
  ./gradlew :app:resolveTestArtifacts \
  --no-build-cache --info --profile --console=plain

GRADLE_USER_HOME="$PWD/bench-gradle-home" \
  ./gradlew :app:resolveTestArtifacts \
  --no-build-cache --info --profile --console=plain
~~~

When comparing cold vs. warm, note the confounders: Wrapper distribution, Daemon startup, Gradle plugin dependencies, JDK provisioning, filesystem snapshots, and `UP-TO-DATE` task outputs. A dedicated user home isolates caches well, yet **the first run is still not pure network time**.

### 23.5. --refresh-dependencies does not mean re-download everything

~~~bash
./gradlew :app:resolveTestArtifacts \
  --refresh-dependencies --info --console=plain
~~~

Gradle can use HTTP HEAD or checksums to confirm artifacts/metadata have not changed; bytes are not necessarily re-downloaded. This flag verifies dependency cache freshness rather than forcing a full cold download.

### 23.6. --offline

~~~bash
./gradlew :app:resolveTestArtifacts \
  --offline --console=plain
~~~

Gradle uses only dependencies already present in the cache and will not contact remote repositories for resolution. If a JUnit artifact is missing, failing is the expected behavior; never fabricate dummy JARs.

## 24. Impact of Repository Order and Changing Versions

Gradle searches repositories in declared order. A repository listed first that repeatedly returns 404 or times out, a distant mirror, or multiple repositories hosting overlapping groups will trigger wasted metadata lookups.

Remedies:

- Place the repository serving most dependencies appropriately.
- Trim redundant repositories and use **content filters** to route groups.
- Use a trusted repository mirror/proxy close to the CI network.
- Pin stable versions or enable dependency locking when reproducibility is required.
- Never fetch POMs/JARs manually via URLs during project configuration.
- Never disable TLS or dependency verification just to shave off a few seconds.

### 24.1. Dynamic/changing modules

A dynamic dependency like:

~~~groovy
dependencies {
    testImplementation 'org.example:sample-utils:1.+'
}
~~~

is a **theoretical snippet, not a dependency in the runnable lab**. Dynamic versions or SNAPSHOT/changing dependencies carry a TTL and can trigger metadata refreshes.

Gradle defaults to caching dynamic version / changing module resolutions for roughly **24 hours**, which can be tuned:

~~~groovy
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor 10, 'minutes'
    resolutionStrategy.cacheChangingModulesFor 4, 'hours'
}
~~~

Short TTLs surface new builds sooner but increase remote requests. Long TTLs can leave developers on stale metadata. Do not impose arbitrary TTLs globally without a clear reason.

### 24.2. Repository stickiness

Gradle records metadata tied to the repository from which an artifact was resolved, preventing silently pulling the same coordinates with differing bytes from another source. Changing repository URLs or ordering can alter hit rates and provenance. Repository strategy is a **correctness and supply-chain issue**, not merely a performance tweak.

### 24.3. Anti-pattern: resolving during the configuration phase

Do not write:

~~~groovy
def jars = configurations.testRuntimeClasspath.files
println jars.size()
~~~

at the top level of `build.gradle`. It forces dependency resolution whenever the project is configured, even for `help` which needs nothing from JUnit. In the lab, **Sync.from(configurations.testRuntimeClasspath)** lets Gradle resolve only when the task actually requires its input files.

## 25. Build Cache, Dependency Cache, and Configuration Cache

| Mechanism | Effect | Signal |
| --- | --- | --- |
| **UP-TO-DATE** | Workspace task outputs remain valid | Task skipped |
| **FROM-CACHE** | Task outputs restored from build cache | Task action does not run |
| **Dependency cache** | Reuses downloaded JARs and module metadata | Not the same as task `FROM-CACHE` |
| **Configuration cache** | Reuses project configuration/task graph | Console reports configuration cache reused |
| **Incremental JavaCompile** | Compiles only changed source parts | `JavaCompile` may still be `EXECUTED` |
| **Compile avoidance** | Downstream skips compile if ABI unchanged | Downstream task can be `UP-TO-DATE` |

Benchmarking **Test forks** requires `Test` actions to actually execute, not restore `FROM-CACHE`. The same applies to **compiler forks**. Conversely, when measuring a warm developer experience, **keep caching enabled**, because that matches what real users experience. The two benchmarks answer different questions.

## 26. Task Timing, Critical Path, and Real Impact

Suppose the tasks are:

~~~text
:library:compileJava     4 s
:app:compileJava         3 s
:app:test                6 s
:app:copyResources       2 s
~~~

If tasks execute sequentially on the critical path, cutting `Test` from 6 to 4 seconds shrinks total build time. If `Test` runs in parallel with another task holding a longer critical path, speeding up `Test` may not reduce total wall time at all.

Therefore:

- Measure `Test` task duration when tuning Test forks.
- Measure compiler task durations when tuning compiler options.
- Measure resolution timing and network activity when tuning Maven repositories.
- **Always** measure end-to-end wall-clock time on the target workflow.
- Identify which tasks lie on the critical path; do not automatically optimize the single longest task if it does not block completion.

Improvement formula:

~~~text
improvement_percent =
    (baseline_median_ms - variant_median_ms)
    / baseline_median_ms * 100
~~~

For example, a baseline median of 5000 ms and variant median of 4500 ms yields an illustrative 10% improvement. That is arithmetic, not an empirical lab measurement.

## 27. Analyzing the CSV

**bench-results/samples.csv** looks like:

~~~csv
scenario,iteration,wall_ms,exit_code
forks1,1,2300.000,0
forks1,2,2200.000,0
forks1,3,2250.000,0
forks2,1,2050.000,0
forks2,2,2080.000,0
forks2,3,2070.000,0
~~~

This is **illustrative data, not real measured output**.

With Python 3, you can compute medians:

~~~python
import csv
from collections import defaultdict
from statistics import median

samples = defaultdict(list)

with open("bench-results/samples.csv",
          encoding="utf-8", newline="") as stream:
    for row in csv.DictReader(stream):
        if int(row["exit_code"]) == 0:
            samples[row["scenario"]].append(
                float(row["wall_ms"]))

for label in sorted(samples):
    values = sorted(samples[label])
    print(label,
          "runs=", len(values),
          "median_ms=", round(median(values), 3),
          "min_ms=", round(values[0], 3),
          "max_ms=", round(values[-1], 3))
~~~

Python is used here strictly for **post-run analysis** and is not needed for the Java 17 lab code. A median across 3 samples is too small to establish statistical significance for tiny differences; collect more samples and check confidence/spread for major decisions.

## 28. Illustrative CI Workflow

Example **.github/workflows/gradle-perf.yml**:

~~~yaml
name: Gradle performance lab

on:
  workflow_dispatch:
  pull_request:

permissions:
  contents: read

jobs:
  benchmark:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Gradle
        uses: gradle/actions/setup-gradle@v6

      - name: Compile benchmark tools
        shell: bash
        run: |
          mkdir -p tools/out
          javac --release 17 -encoding UTF-8 -d tools/out \
            tools/src/demo/tools/Fixtures.java \
            tools/src/demo/tools/Measure.java

      - name: Warm up the build
        run: |
          ./gradlew :app:test -PbenchTests=true \
            --no-build-cache --console=plain

      - name: Compare test fork counts
        shell: bash
        run: |
          java -cp tools/out demo.tools.Measure \
            forks1 3 ./gradlew :app:test \
            -PbenchTests=true -PtestForks=1 \
            -PforkEvery=0 --no-build-cache \
            --max-workers=4 --console=plain

          java -cp tools/out demo.tools.Measure \
            forks2 3 ./gradlew :app:test \
            -PbenchTests=true -PtestForks=2 \
            -PforkEvery=0 --no-build-cache \
            --max-workers=4 --console=plain

      - name: Preserve logs and test results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: gradle-performance-results
          path: |
            bench-results/**
            app/build/test-results/test/TEST-*.xml
          if-no-files-found: warn
          retention-days: 14
~~~

**Limitations:** GitHub-hosted shared runners have noisy neighbors, vCPU/memory quotas, and specific cache policies. This script teaches the workflow rather than delivering high-precision numbers for a few-percent delta. For critical benchmarks, use dedicated runners, multiple batches, pinned JDK/Gradle images, and log verification.

Never supply signing keys or Maven publish tokens to PR benchmarks. Never use **continue-on-error** or **|| true** to mask test/benchmark failures. Uploading logs on failure is fine, provided you do not upload environment dumps or a Gradle user home containing credentials as public artifacts.

## 29. Common Measurement Errors

| Symptom | Likely cause | Check / fix |
| --- | --- | --- |
| `forks=4` slower than `forks=2` | CPU/RAM/I/O contention | Inspect cores, RSS, and active test worker count |
| `forkEvery=1` very slow | Frequent JVM startup | Use `forkEvery=0` or a large value if leaks exist |
| Tests fail under parallel | Shared database, port, filesystem | Isolate per worker, reset state |
| `Test` reports `NO-SOURCE` while build is green | Test classes not discovered | Inspect test source sets / JUnit XML |
| `Test` is `UP-TO-DATE` during benchmark | Action did not run | Enable `benchTests=true`, `--no-build-cache` |
| `Test` reports `FROM-CACHE` | Outputs restored | Use `--no-build-cache` to measure execution |
| `--rerun-tasks` slows test benchmark | Forces compiler dependencies to re-run too | Use opt-in `benchTests` on the `Test` task |
| Compiler fork shows no difference | Project too small, startup/noise dominates | Measure a real project with many Java sources |
| Compiler fork triggers OOM | Too many compiler/JVMs | Reduce workers, inspect RSS/GC |
| `compileJava` runs after source edit | Source/ABI/input changes | `--info`, incremental compilation |
| `:app:compileJava` skips after lib method-body edit | Expected compile avoidance | Verify ABI and outputs |
| Copy task is super fast on 2nd run | `UP-TO-DATE` or OS page cache | Clear only destination when measuring fresh copy |
| Tiny files are slow | Metadata/IOPS overhead | Compare same total bytes with differing file counts |
| Cold dependency resolution is slow | Metadata/downloads, new Daemon | Use dedicated `GRADLE_USER_HOME` and network logs |
| `--refresh-dependencies` skips re-downloading all | HEAD/checksum reuse | Expected Gradle behavior |
| `--offline` fails | JAR/metadata missing from cache | Warm cache or configure repo |
| Build Scan unavailable | Plugin/server/TOS/policy | Use local `--profile` and `--info` |
| Sum of task times exceeds wall time | Overlapping tasks | Inspect timeline / critical path |
| CI suspiciously fast | Test filtering/skipping/cache | Check outcomes and JUnit counts |
| Console flooded with logs | `showStandardStreams`/`--debug` | Turn off while benchmarking |
| Source edited between A/B | Workloads no longer equivalent | Pin commit |
| Wrapper/JDK changed | Compiler/process behavior differs | Hold toolchain fixed |
| Untrusted Maven mirror | Optimization introduces supply-chain risk | Enforce TLS, verification, approval |
| Reports disabled | Benchmark “faster” at cost of CI diagnostics | Retain required reports |
| Increasing heap gives no speedup | Not memory-bound | Inspect GC, CPU, and I/O |
| Remote cache slows build | Download/unpack cost > task execution | Measure actual hit cost |
| Cache metric treated as CPU time | Cached outputs are not execution | Inspect task outcomes |
| Single fastest run picked | Cherry-picking | Report median/variance with adequate samples |

## 30. Practice Exercises

### Exercise 1 — Baseline

Run **./gradlew :app:test --profile**. Read the report, confirm all four test methods ran, and separate compilation time from test task time.

### Exercise 2 — Test forks

Measure `testForks=1, 2, 4` using `Measure`; check median and peak memory. Is `forks4` guaranteed to be fastest? Why or why not?

### Exercise 3 — forkEvery

Hold `testForks=1`, compare `forkEvery=0` and `1`. Use `showTestWorkers` in a single diagnostic run to observe worker IDs, then turn logging back off when benchmarking.

### Exercise 4 — Compiler fork

Compare `compilerFork=false/true` with `--rerun-tasks --no-build-cache` and inspect per-`JavaCompile` profile timings. Explain the difference between compiler processes and Test JVMs.

### Exercise 5 — Incremental compilation

Edit a method body in `library` while keeping the public signature identical, and run `:app:compileJava` without `--rerun-tasks`. Explain compile avoidance.

### Exercise 6 — ABI change

On an experimental branch, change `library`'s public API and update the consumer. Why must `app`'s `JavaCompile` re-run?

### Exercise 7 — Small-file I/O

Use `Fixtures` to compare 64 × 64 KiB vs. 512 × 8 KiB—same total bytes, different file counts. Measure a fresh copy and note the OS cache state.

### Exercise 8 — I/O throughput

Increase the workload to 64 MiB and measure on a local SSD vs. a network-mounted directory if permitted. Why is end-to-end wall time not purely disk throughput?

### Exercise 9 — Cold dependencies

Use a dedicated `GRADLE_USER_HOME` and run `resolveTestArtifacts` cold and warm. Record download counts, task outcomes, and JVM startup confounders.

### Exercise 10 — --refresh-dependencies

Inspect `--info`; why does refreshing metadata not necessarily re-download the same JAR?

### Exercise 11 — --offline

After warming the cache, run `--offline`; then test adding a new uncached test dependency on an experimental branch. Explain the failure.

### Exercise 12 — Configuration-phase anti-pattern

Temporarily read **configurations.testRuntimeClasspath.files** at the top level of `build.gradle` and run `help`. Observe dependencies resolving prematurely; then revert.

### Exercise 13 — Reports and quality

Measure JUnit HTML/XML overhead across many test classes. Which reports must CI keep to diagnose failures?

### Exercise 14 — Memory contention

On a memory-constrained runner, compare 2 forks vs. 4 forks. Monitor RSS/GC to avoid recommending OOM-prone settings.

### Exercise 15 — CI regression detection

Build a 5–10 repetition workflow, archive CSV/logs, and flag regressions only when deltas exceed the noise band while tests continue to pass.

### Exercise 16 — Critical path

Identify a slow task that is not on the critical path. Will optimizing that task always lower wall-clock time?

### Exercise 17 — Security

An internal repository proxy is faster but lacks TLS and dependency verification. Should you adopt it purely for speed? Design a proper remediation.

## 31. Self-Check Questions

1. How does wall time differ from task duration?
2. Why shouldn't you sum all task durations to get total build time?
3. What is the default for `Test.maxParallelForks`?
4. What is the default for `Test.forkEvery`?
5. What does `maxParallelForks` control?
6. What does `forkEvery` control?
7. Does `forkEvery=1` guarantee faster builds?
8. How does `--parallel` differ from Test forks?
9. What does `--max-workers` affect?
10. Is JUnit Jupiter parallel mode the same as Gradle forking?
11. What memory do JVM test workers consume outside the heap?
12. Why can increasing forks trigger flakiness?
13. What does `JavaCompile.options.fork` do?
14. When can compiler forking help?
15. How does incremental compilation differ from compile avoidance?
16. When should you NOT use `--rerun-tasks`?
17. Why pair `benchTests=true` with `--no-build-cache`?
18. Do `UP-TO-DATE` and `FROM-CACHE` measure task execution?
19. Does dependency resolution always download JARs?
20. Does `--refresh-dependencies` re-download every artifact?
21. What happens with `--offline` if an artifact is missing from the cache?
22. Why does repository order affect latency?
23. Why avoid resolving dependencies in the configuration phase?
24. Does an `UP-TO-DATE` `Sync` task measure disk I/O?
25. Why are many small files harder to process than fewer large files of the same total bytes?
26. How does the OS page cache affect benchmarks?
27. Why is warm-up needed?
28. Why collect multiple samples and alternate A/B order?
29. Does the median eliminate all noise?
30. What privacy concern can Build Scan raise?
31. How does the Gradle dependency cache differ from the build cache?
32. Which phase does the configuration cache optimize?
33. Why doesn't increasing heap fix a disk bottleneck?
34. How can CI CPU quota differ from reported host core counts?
35. What should accompany any performance recommendation?

**Suggested answers:** (1) full command vs. single task; (2) parallel overlap; (3) 1; (4) 0; (5) concurrent test JVMs; (6) classes per worker process; (7) no; (8) task scheduling vs. test concurrency; (9) worker budget; (10) no; (11) metaspace/native/thread stacks; (12) shared state; (13) separate compiler process; (14) easing GC pressure in large builds; (15) selective recompile vs. skipping downstream; (16) when measuring compile avoidance; (17) ensures `Test` action executes; (18) no; (19) no; (20) no; (21) fails if cache is missing artifacts; (22) sequential repo lookups; (23) triggers network/I/O even on `help`; (24) no; (25) metadata/opens/IOPS; (26) warm reads served from RAM; (27) JVM/dependency/daemon state; (28) reduces bias; (29) no; (30) uploading build diagnostics to a service; (31) task outputs vs. dependencies; (32) configuration; (33) different bottleneck; (34) virtualization/container quota; (35) commit/Gradle/JDK/hardware/cache/outcomes/test counts/timings/variance.

## 32. Practical Project Application Checklist

- [ ] Clearly identify the target workflow: incremental developer vs. cold CI.
- [ ] Establish a baseline and isolate one primary variable per measurement.
- [ ] Record Gradle Wrapper, JDK, plugins, and source commit.
- [ ] Fix CPU/vCPU, RAM, filesystem type, and runner image.
- [ ] Include warm-up runs and at least several repetitions.
- [ ] Never confuse `EXECUTED` with `UP-TO-DATE`/`FROM-CACHE`.
- [ ] Never treat `NO-SOURCE`/`SKIPPED` as a passing test suite.
- [ ] Track both individual task durations and total wall-clock time.
- [ ] Understand `Test.maxParallelForks` and `forkEvery` are distinct knobs.
- [ ] Stay within the memory/CPU budget when raising test forks.
- [ ] Verify isolation of test files, DBs, sockets, and external services.
- [ ] Monitor GC, RSS, and process startup when adjusting fork policies.
- [ ] Evaluate compiler forking only when compiler actions actually run.
- [ ] Measure incremental compilation without `--rerun-tasks`.
- [ ] Evaluate compile avoidance against public ABI changes.
- [ ] Track file count, byte count, disk type, latency, and OS page cache in I/O tests.
- [ ] Prepare clean copy destinations properly when measuring fresh copies.
- [ ] Separate dependency metadata resolution from artifact downloads.
- [ ] Never wipe `~/.gradle` indiscriminately; use a dedicated Gradle User Home.
- [ ] Do not misinterpret `--refresh-dependencies` as “re-download everything”.
- [ ] Never resolve dependency files during configuration time.
- [ ] Keep Maven repositories, TLS, and verification secure.
- [ ] Retain JUnit XML/report evidence in CI on failure.
- [ ] Inspect the critical path before prioritizing optimizations.
- [ ] Compute median, min/max, and variance instead of cherry-picking.
- [ ] Alternate A/B execution order whenever possible.
- [ ] Retain changes only when reproducibly faster without sacrificing correctness.
- [ ] Keep a rollback plan if a change raises flakiness or OOMs.

## 33. Official Documentation

- [Gradle — Improve the Performance of Gradle Builds](https://docs.gradle.org/current/userguide/performance.html)
- [Gradle — Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Building Java & JVM projects](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html)
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html)
- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html)
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — Profile report option](https://docs.gradle.org/current/userguide/command_line_interface.html)
- [Gradle Develocity — Build Scans](https://gradle.com/develocity/)
- [Gradle Profiler — GitHub project](https://github.com/gradle/gradle-profiler)

**Conclusion:** Test forks, the compiler, filesystem I/O, and dependency resolution can all slow down a Gradle build, yet each demands different measurements. **maxParallelForks** controls concurrent Test JVMs, while **forkEvery** controls JVM replacement frequency; **JavaCompile.options.fork** governs compiler processes; I/O requires tracking file counts, bytes, and latency; and dependency resolution must separate metadata lookups from artifact downloads. Combining **--profile**, **--info**, task outcomes, Java 17 CSV benchmarks, controlled repetitions, and critical-path analysis enables targeted optimizations grounded in evidence rather than guesswork.
